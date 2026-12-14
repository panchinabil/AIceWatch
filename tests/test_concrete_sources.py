
from datetime import datetime, timezone
from pathlib import Path

import pytest

from AIceWatch.core import get_db, set_workspace
from AIceWatch.schema import (
    AcquisitionRegistry,
    AISNMEASource,
    CreateEvery,
    CreateNow,
    HTTPCamera,
    HTTPTelemetrySource,
    ImageArchive,
    ImportAll,
    SourceRegistry,
    TelemetryArchive,
    Watch,
    WatchedImageFolder,
    WatchedTelemetryFile,
)
from AIceWatch.sensors import (
    acquisition_modes_for,
    execute_acquisition,
    load_sources,
    new_acquisition,
    new_ais_source,
    new_http_telemetry_source,
    save_acquisition,
    save_source_registry,
    source_status,
)


def source_fixture_set(mock_sources):
    return [
        HTTPCamera(id="urn:test:camera", title="Camera", url=mock_sources.camera_url),
        HTTPTelemetrySource(id="urn:test:http", title="HTTP", url=mock_sources.telemetry_url),
        new_ais_source("AIS", mock_sources.ais_address),
        ImageArchive(id="urn:test:archive", title="Archive", path=str(mock_sources.image_folder)),
        WatchedImageFolder(id="urn:test:watch-images", title="Watch images", path=str(mock_sources.image_folder)),
        TelemetryArchive(id="urn:test:telemetry-archive", title="Telemetry archive", path=str(mock_sources.telemetry_csv)),
        WatchedTelemetryFile(id="urn:test:watched-telemetry", title="Watched telemetry", path=str(mock_sources.telemetry_csv)),
    ]


def test_source_registry_and_modes(tmp_path, mock_sources):
    set_workspace(tmp_path)
    camera, http, ais, archive, watched, telemetry, watched_telemetry = source_fixture_set(mock_sources)
    registry = SourceRegistry(
        http_cameras=[camera],
        http_telemetry=[http],
        ais_nmea=[ais],
        image_archives=[archive],
        watched_image_folders=[watched],
        telemetry_archives=[telemetry],
        watched_telemetry_files=[watched_telemetry],
    )
    save_source_registry(registry)

    assert {type(source) for source in load_sources()} == {
        HTTPCamera,
        HTTPTelemetrySource,
        AISNMEASource,
        ImageArchive,
        WatchedImageFolder,
        TelemetryArchive,
        WatchedTelemetryFile,
    }
    assert acquisition_modes_for(camera) == [CreateNow, CreateEvery]
    assert acquisition_modes_for(archive) == [ImportAll]
    assert acquisition_modes_for(watched) == [Watch]


def test_acquisition_models_for_every_telemetry(tmp_path, mock_sources):
    set_workspace(tmp_path)
    sources = source_fixture_set(mock_sources)
    camera = sources[0]
    telemetry_sources = [*sources[1:3], *sources[5:7]]
    start = datetime.now(timezone.utc).isoformat(timespec="seconds")

    for telemetry in [None, *telemetry_sources]:
        acquisition = new_acquisition(CreateNow, camera, telemetry, cruise="c1", start_at=start)
        save_acquisition(acquisition)
        assert acquisition.cruise == "c1"
        assert acquisition.image_source_id == camera.id
        assert acquisition.telemetry_source_id == (telemetry.id if telemetry else None)

    recurring = new_acquisition(CreateEvery, camera, telemetry_sources[0], cruise="c1", start_at=start, interval_s=30, enabled=True)
    assert recurring.interval_s == 30
    assert recurring.enabled is True


def test_source_status_is_derived(tmp_path, mock_sources):
    set_workspace(tmp_path)
    camera, http, _, archive, watched, telemetry, watched_telemetry = source_fixture_set(mock_sources)
    assert source_status(camera).value == "available"
    assert source_status(archive).value == "available"
    assert source_status(watched).value == "available"
    assert source_status(telemetry).value == "available"
    assert source_status(watched_telemetry).value == "available"
    assert source_status(http).value == "available"


def test_source_status_reports_failures_and_unknown(tmp_path, mock_sources):
    set_workspace(tmp_path)
    camera, http, ais, archive, watched, telemetry, watched_telemetry = source_fixture_set(mock_sources)
    assert source_status(ais).value == "unknown"
    mock_sources.camera_fail = True
    mock_sources.telemetry_fail = True
    assert source_status(camera).value == "unavailable"
    assert source_status(http).value == "unavailable"
    archive_path = Path(archive.path)
    archive_path.rename(tmp_path / "missing-images")
    assert source_status(archive).value == "unavailable"
    assert source_status(watched).value == "unavailable"
    (tmp_path / "missing-images").rename(archive_path)
    telemetry_path = Path(telemetry.path)
    telemetry_path.rename(tmp_path / "missing.csv")
    assert source_status(telemetry).value == "unavailable"
    assert source_status(watched_telemetry).value == "unavailable"
    (tmp_path / "missing.csv").rename(telemetry_path)


def test_invalid_acquisition_pair_rejected(tmp_path, mock_sources):
    set_workspace(tmp_path)
    camera, _, _, archive, _, _, _ = source_fixture_set(mock_sources)
    with pytest.raises(ValueError):
        new_acquisition(ImportAll, camera, cruise="c1")
    with pytest.raises(ValueError):
        new_acquisition(CreateNow, archive, cruise="c1")


def test_form_models_require_concrete_fields(mock_sources):
    with pytest.raises(Exception):
        HTTPCamera(title="missing URL")
    with pytest.raises(Exception):
        AISNMEASource(title="missing address")
    with pytest.raises(Exception):
        WatchedImageFolder(title="missing path")


def test_acquisition_execution_counts(tmp_path, mock_sources):
    set_workspace(tmp_path)
    get_db(str(tmp_path / "index.db"))
    camera, http, _, archive, watched, _, _ = source_fixture_set(mock_sources)
    save_source_registry(
        SourceRegistry(
            http_cameras=[camera],
            image_archives=[archive],
            watched_image_folders=[watched],
        )
    )

    from AIceWatch.core import index_cruise

    acquisitions = {}
    for name, model, image_source in (("camera", CreateNow, camera), ("archive", ImportAll, archive), ("watch", Watch, watched)):
        folder = tmp_path / name
        (folder / "images").mkdir(parents=True)
        index_cruise(folder, name=name)
        acquisitions[name] = new_acquisition(model, image_source, cruise=name, interval_s=2, enabled=True)
        save_acquisition(acquisitions[name])

    execute_acquisition(acquisitions["camera"])
    execute_acquisition(acquisitions["archive"])
    assert get_db()[2].count_where("cruise=?", ["camera"]) == 1
    assert get_db()[2].count_where("cruise=?", ["archive"]) == 1

    execute_acquisition(acquisitions["watch"])
    assert get_db()[2].count_where("cruise=?", ["watch"]) == 1
    mock_sources.add_image("2026-01-01T10-00-10")
    execute_acquisition(acquisitions["watch"])
    assert get_db()[2].count_where("cruise=?", ["watch"]) == 2


def test_execution_enriches_http_and_file_acquisitions(tmp_path, mock_sources):
    set_workspace(tmp_path)
    get_db(str(tmp_path / "index.db"))
    camera, http, _, archive, _, telemetry, _ = source_fixture_set(mock_sources)
    save_source_registry(
        SourceRegistry(
            http_cameras=[camera],
            http_telemetry=[http],
            image_archives=[archive],
            telemetry_archives=[telemetry],
        )
    )
    from AIceWatch.core import get_record, index_cruise

    for name, image, telemetry_source, model in (
        ("http", camera, http, CreateNow),
        ("file", archive, telemetry, ImportAll),
    ):
        folder = tmp_path / name
        (folder / "images").mkdir(parents=True)
        index_cruise(folder, name=name)
        acquisition = new_acquisition(model, image, telemetry_source, cruise=name)
        save_acquisition(acquisition)
        execute_acquisition(acquisition)

    assert get_record("http", next(iter(get_db()[2].rows_where("cruise=?", ["http"])))["stem"]).lat == pytest.approx(78.2232)
    assert get_record("file", "2026-01-01T10-00-00").lon == pytest.approx(15.6469)


def test_stale_live_reading_is_not_attached(tmp_path):
    from AIceWatch.sensors import ingest_telemetry, read_telemetry, save_telemetry_sources

    set_workspace(tmp_path)
    feed = new_http_telemetry_source("Pushed feed", "")
    save_telemetry_sources([feed])
    reading = ingest_telemetry(feed, {"lat": 78.2, "lon": 15.6})
    taken = datetime.fromisoformat(reading["timestamp"])
    assert read_telemetry(feed, taken)["lat"] == 78.2
    assert read_telemetry(feed, taken.replace(year=taken.year - 1)) is None
