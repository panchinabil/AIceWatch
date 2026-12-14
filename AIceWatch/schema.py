from __future__ import annotations

import re
import sys
from datetime import (
    date,
    datetime,
    time
)
from decimal import Decimal
from enum import Enum
from typing import (
    Any,
    ClassVar,
    Literal,
    Optional,
    Union
)

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    RootModel,
    SerializationInfo,
    SerializerFunctionWrapHandler,
    field_validator,
    model_serializer
)


metamodel_version = "1.12.0"
version = "None"


class ConfiguredBaseModel(BaseModel):
    model_config = ConfigDict(
        serialize_by_alias = True,
        validate_by_name = True,
        validate_assignment = True,
        validate_default = True,
        extra = "forbid",
        arbitrary_types_allowed = True,
        use_enum_values = True,
        strict = False,
    )





class LinkMLMeta(RootModel):
    root: dict[str, Any] = {}
    model_config = ConfigDict(frozen=True)

    def __getattr__(self, key:str):
        return getattr(self.root, key)

    def __getitem__(self, key:str):
        return self.root[key]

    def __setitem__(self, key:str, value):
        self.root[key] = value

    def __contains__(self, key:str) -> bool:
        return key in self.root


linkml_meta = LinkMLMeta({'default_prefix': 'aicewatch',
     'default_range': 'string',
     'description': 'The LinkML schema for everything AIceWatch saves: '
                    'observations with their masks and IceWatch parameters, '
                    'ontology classes, cameras and other sources, acquisitions and '
                    'users.',
     'id': 'https://w3id.org/aicewatch/schema',
     'imports': ['linkml:types'],
     'license': 'https://www.gnu.org/licenses/gpl-3.0.html',
     'name': 'aicewatch',
     'prefixes': {'aicewatch': {'prefix_prefix': 'aicewatch',
                                'prefix_reference': 'https://w3id.org/aicewatch/schema/'},
                  'aw': {'prefix_prefix': 'aw',
                         'prefix_reference': 'https://w3id.org/aicewatch/labels#'},
                  'dcterms': {'prefix_prefix': 'dcterms',
                              'prefix_reference': 'http://purl.org/dc/terms/'},
                  'geo': {'prefix_prefix': 'geo',
                          'prefix_reference': 'http://www.w3.org/2003/01/geo/wgs84_pos#'},
                  'hctl': {'prefix_prefix': 'hctl',
                           'prefix_reference': 'https://www.w3.org/2019/wot/hypermedia#'},
                  'linkml': {'prefix_prefix': 'linkml',
                             'prefix_reference': 'https://w3id.org/linkml/'},
                  'owl': {'prefix_prefix': 'owl',
                          'prefix_reference': 'http://www.w3.org/2002/07/owl#'},
                  'prov': {'prefix_prefix': 'prov',
                           'prefix_reference': 'http://www.w3.org/ns/prov#'},
                  'rdfs': {'prefix_prefix': 'rdfs',
                           'prefix_reference': 'http://www.w3.org/2000/01/rdf-schema#'},
                  'seaice_dev': {'prefix_prefix': 'seaice_dev',
                                 'prefix_reference': 'http://purl.org/wmo/seaice/development#'},
                  'seaice_form': {'prefix_prefix': 'seaice_form',
                                  'prefix_reference': 'http://purl.org/wmo/seaice/form#'},
                  'skos': {'prefix_prefix': 'skos',
                           'prefix_reference': 'http://www.w3.org/2004/02/skos/core#'},
                  'td': {'prefix_prefix': 'td',
                         'prefix_reference': 'https://www.w3.org/2019/wot/td#'}},
     'source_file': 'AIceWatch/aicewatch.yaml',
     'title': 'AIceWatch Domain Schema'} )

class SourceAvailabilityEnum(str, Enum):
    available = "available"
    unavailable = "unavailable"
    unknown = "unknown"


class AcquisitionStatusEnum(str, Enum):
    stopped = "stopped"
    waiting = "waiting"
    running = "running"
    error = "error"


class RoleEnum(str, Enum):
    viewer = "viewer"
    """
    Can look at cruises, observations and masks, but not change them.
    """
    annotator = "annotator"
    """
    Can create and edit observation masks and IceWatch parameters.
    """
    reviewer = "reviewer"
    """
    Can accept or reject changes that agents and annotators propose.
    """
    admin = "admin"
    """
    Can also edit ontologies, sources and users.
    """
    agent = "agent"
    """
    An automated agent. Its changes are only proposals until a reviewer accepts them.
    """


class ProvenanceSourceEnum(str, Enum):
    human = "human"
    """
    Created or edited directly by a human observer.
    """
    agent = "agent"
    """
    Proposed by an AI agent or automated segmentation model.
    """
    sensor = "sensor"
    """
    Imported from a camera or other source on board.
    """


class StageOfDevEnum(str, Enum):
    """
    IceWatch (ASSIST) ice types. Each names the AIceWatch class it means (`meaning`) or the classes it is close to (`close_mappings`); a class without a code takes the code of the nearest class above it.
    """
    number_10_COLONCOLON_Frazil = "10 :: Frazil"
    number_11_COLONCOLON_Shuga = "11 :: Shuga"
    number_12_COLONCOLON_Grease = "12 :: Grease"
    number_13_COLONCOLON_Slush = "13 :: Slush"
    number_20_COLONCOLON_Nilas = "20 :: Nilas"
    number_30_COLONCOLON_Pancakes = "30 :: Pancakes"
    number_40_COLONCOLON_Young_Grey_Ice_10_15cm = "40 :: Young Grey Ice, 10-15cm"
    number_50_COLONCOLON_Young_Grey_Ice_15_30cm = "50 :: Young Grey Ice, 15-30cm"
    number_60_COLONCOLON_First_Year_LESS_THAN_SIGN_70cm = "60 :: First Year, < 70cm"
    number_70_COLONCOLON_First_Year_70_120cm = "70 :: First Year, 70-120cm"
    number_80_COLONCOLON_First_Year_GREATER_THAN_SIGN_120cm = "80 :: First Year, > 120cm"
    number_75_COLONCOLON_Second_Year = "75 :: Second Year"
    number_85_COLONCOLON_Multiyear = "85 :: Multiyear"
    number_90_COLONCOLON_Brash = "90 :: Brash"
    number_95_COLONCOLON_Fast_Ice = "95 :: Fast Ice"


class FloeSizeEnum(str, Enum):
    """
    IceWatch (ASSIST) floe sizes, with the AIceWatch classes they mean.
    """
    number_100_COLONCOLON_Pancakes = "100 :: Pancakes"
    number_200_COLONCOLON_New_sheet_ice = "200 :: New sheet ice"
    number_300_COLONCOLON_BrashSOLIDUSBroken_ice = "300 :: Brash/Broken ice"
    number_400_COLONCOLON_Cake_ice_LESS_THAN_SIGN_20m = "400 :: Cake ice, < 20m"
    number_500_COLONCOLON_Small_floes_20_100m = "500 :: Small floes, 20-100m"
    number_600_COLONCOLON_Medium_floes_100_500m = "600 :: Medium floes, 100-500m"
    number_700_COLONCOLON_Large_floes_500_2000m = "700 :: Large floes, 500-2000m"
    number_800_COLONCOLON_Vast_floes_GREATER_THAN_SIGN_2000m = "800 :: Vast floes, > 2000m"
    number_900_COLONCOLON_Bergy_floes = "900 :: Bergy floes"


class CountsEnum(str, Enum):
    """
    How a region counts in the ice concentration. Each top-level class sets it for the classes below it.
    """
    ice = "ice"
    """
    Counted as ice.
    """
    water = "water"
    """
    Counted as water.
    """
    mixed = "mixed"
    """
    Ice and water too finely mixed to draw apart; not counted, and left for the observer to estimate.
    """
    none = "none"
    """
    Not counted (sky, the ship, land, regions that cannot be classified).
    """


class HeadingEnum(str, Enum):
    """
    The heading a class of sea ice is listed under in the class tree. Headings are not classes; a region can carry labels from several of them, since they describe the same ice.
    """
    stage = "stage"
    """
    Stage of development.
    """
    form = "form"
    """
    Form, including floe size.
    """
    surface = "surface"
    """
    Surface features such as ridges, snow and dirt.
    """
    melt = "melt"
    """
    Stages of melting, such as melt ponds.
    """


class RectificationSourceEnum(str, Enum):
    """
    How a rectification's homography was obtained.
    """
    marker = "marker"
    """
    Extracted from a reference marker placed in an image.
    """
    file = "file"
    """
    Imported from a homography file.
    """
    archive = "archive"
    """
    Read from a homography archive, which holds one file per image.
    """
    feed = "feed"
    """
    Read from a live homography feed, such as a camera and lidar rig.
    """


class ReconcileRuleEnum(str, Enum):
    """
    How the stage and form of an IceWatch category are chosen when its layers have different ones.
    """
    area = "area"
    """
    The stage and the form that cover the largest area in the category.
    """
    first = "first"
    """
    The stage and the form of the first layer in the layer list that has one.
    """
    agree = "agree"
    """
    Only a stage or form all the category's layers agree on; otherwise it is left for the observer.
    """


class OpenWaterCharEnum(str, Enum):
    """
    IceWatch (ASSIST) open water types, with the AIceWatch classes that suggest them.
    """
    number_0_COLONCOLON_No_openings = "0 :: No openings"
    number_1_COLONCOLON_Small_cracks = "1 :: Small cracks"
    number_2_COLONCOLON_Very_narrow_breaks_LESS_THAN_SIGN50m = "2 :: Very narrow breaks, <50m"
    number_3_COLONCOLON_Narrow_breaks_50_200m = "3 :: Narrow breaks, 50-200m"
    number_4_COLONCOLON_Wide_breaks_200_500m = "4 :: Wide breaks, 200-500m"
    number_5_COLONCOLON_Very_wide_breaks_GREATER_THAN_SIGN500m = "5 :: Very wide breaks >500m"
    number_6_COLONCOLON_Leads = "6 :: Leads"
    number_7_COLONCOLON_Polynya = "7 :: Polynya"
    number_8_COLONCOLON_Water_broken_only_by_scattered_floes = "8 :: Water broken only by scattered floes"
    number_9_COLONCOLON_Open_sea = "9 :: Open sea"
    number_10_COLONCOLON_Strips_and_patches = "10 :: Strips and patches"



class Record(ConfiguredBaseModel):
    """
    Anything AIceWatch saves with an id, such as a cruise, a user or a source.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'abstract': True, 'from_schema': 'https://w3id.org/aicewatch/schema'})

    id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class NamedRecord(Record):
    """
    Something with a name and an optional description, such as a source or an ontology.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'abstract': True, 'from_schema': 'https://w3id.org/aicewatch/schema'})

    title: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord', 'PropertyAffordance']} })
    description: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord']} })
    id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class TreeRecord(Record):
    """
    Something placed in a tree, such as an ontology class.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'abstract': True, 'from_schema': 'https://w3id.org/aicewatch/schema'})

    parent_id: Optional[str] = Field(default=None, description="""Identifier of the item above it in the tree.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TreeRecord']} })
    order: Optional[int] = Field(default=None, description="""Position among the items under the same parent.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TreeRecord', 'Edge']} })
    id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class Edge(Record):
    """
    A link from one saved item to another, such as a cruise to the source it uses.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema'})

    subject_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Edge']} })
    predicate: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Edge']} })
    object_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Edge']} })
    order: Optional[int] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['TreeRecord', 'Edge']} })
    metadata: Optional[Any] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Edge']} })
    id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class RecordCollection(ConfiguredBaseModel):
    """
    A file that lists items of one kind, such as `sources.yaml` or the user list.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'abstract': True, 'from_schema': 'https://w3id.org/aicewatch/schema'})

    pass


class SourceRecord(NamedRecord):
    """
    Where images, positions, homographies or label images come from, such as a camera, a receiver or a folder.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'abstract': True,
         'from_schema': 'https://w3id.org/aicewatch/schema',
         'slot_usage': {'id': {'identifier': True, 'name': 'id', 'required': True}}})

    origin: str = Field(default=..., description="""sensor or filesystem""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord']} })
    artifact: str = Field(default=..., description="""image, telemetry, homography or labels""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord']} })
    capabilities: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord']} })
    title: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord', 'PropertyAffordance']} })
    description: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord']} })
    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class SourceStatus(ConfiguredBaseModel):
    """
    Whether a source can be reached right now. It is checked when needed and not saved.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema'})

    value: SourceAvailabilityEnum = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatus', 'LabelValue']} })
    checked_at: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatus']} })
    reason: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatus']} })


class SensorSource(SourceRecord):
    """
    A device on the network, such as a camera or an AIS receiver.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'abstract': True,
         'from_schema': 'https://w3id.org/aicewatch/schema',
         'slot_usage': {'origin': {'ifabsent': 'string(sensor)', 'name': 'origin'}}})

    origin: str = Field(default="sensor", description="""sensor or filesystem""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord'], 'ifabsent': 'string(sensor)'} })
    artifact: str = Field(default=..., description="""image, telemetry, homography or labels""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord']} })
    capabilities: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord']} })
    title: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord', 'PropertyAffordance']} })
    description: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord']} })
    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class FilesystemSource(SourceRecord):
    """
    A folder or file on this computer.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'abstract': True,
         'from_schema': 'https://w3id.org/aicewatch/schema',
         'slot_usage': {'origin': {'ifabsent': 'string(filesystem)', 'name': 'origin'}}})

    path: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FilesystemSource', 'ObservationView']} })
    origin: str = Field(default="filesystem", description="""sensor or filesystem""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord'], 'ifabsent': 'string(filesystem)'} })
    artifact: str = Field(default=..., description="""image, telemetry, homography or labels""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord']} })
    capabilities: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord']} })
    title: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord', 'PropertyAffordance']} })
    description: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord']} })
    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class OntologyNode(TreeRecord):
    """
    One class that annotators can give a region.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'class_uri': 'skos:Concept',
         'from_schema': 'https://w3id.org/aicewatch/schema',
         'slot_usage': {'id': {'description': 'Unique slug or IRI fragment for the '
                                              'class.',
                               'identifier': True,
                               'name': 'id',
                               'required': True},
                        'parent_id': {'name': 'parent_id', 'slot_uri': 'skos:broader'}}})

    label: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['OntologyNode', 'Ontology', 'ApiToken'],
         'slot_uri': 'skos:prefLabel'} })
    definition: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['OntologyNode'], 'slot_uri': 'skos:definition'} })
    color_hex: Optional[str] = Field(default="#808080", json_schema_extra = { "linkml_meta": {'domain_of': ['OntologyNode'],
         'ifabsent': 'string(#808080)',
         'slot_uri': 'aicewatch:labelColor'} })
    counts: CountsEnum = Field(default=..., description="""How a region with this class counts in the ice concentration, from the top-level class above it.""", json_schema_extra = { "linkml_meta": {'domain_of': ['OntologyNode']} })
    listed_under: Optional[HeadingEnum] = Field(default=None, description="""The heading a class of sea ice is listed under, from the nearest class above it that has one.""", json_schema_extra = { "linkml_meta": {'domain_of': ['OntologyNode']} })
    same_as_id: Optional[str] = Field(default=None, description="""A class with the same meaning. A class has a parent or a same-as class, not both.""", json_schema_extra = { "linkml_meta": {'domain_of': ['OntologyNode'], 'slot_uri': 'skos:exactMatch'} })
    ontology_id: Optional[str] = Field(default=None, description="""Identifier of the ontology that defines the class.""", json_schema_extra = { "linkml_meta": {'domain_of': ['OntologyNode', 'OntologyVersion']} })
    parent_id: Optional[str] = Field(default=None, description="""Identifier of the item above it in the tree.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TreeRecord'], 'slot_uri': 'skos:broader'} })
    order: Optional[int] = Field(default=None, description="""Position among the items under the same parent.""", json_schema_extra = { "linkml_meta": {'domain_of': ['TreeRecord', 'Edge']} })
    id: str = Field(default=..., description="""Unique slug or IRI fragment for the class.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })

    @field_validator('color_hex')
    def pattern_color_hex(cls, v):
        pattern=re.compile(r"^#[0-9A-Fa-f]{6}$")
        if isinstance(v, list):
            for element in v:
                if isinstance(element, str) and not pattern.search(element):
                    err_msg = f"Invalid color_hex format: {element}"
                    raise ValueError(err_msg)
        elif isinstance(v, str) and not pattern.search(v):
            err_msg = f"Invalid color_hex format: {v}"
            raise ValueError(err_msg)
        return v


class Ontology(NamedRecord):
    """
    A set of annotation classes. Read-only ontologies ship with AIceWatch; workspace ontologies are created and edited in the app.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'class_uri': 'owl:Ontology',
         'from_schema': 'https://w3id.org/aicewatch/schema',
         'slot_usage': {'description': {'name': 'description',
                                        'slot_uri': 'rdfs:comment'},
                        'id': {'description': 'URL-safe identifier, also the file name '
                                              'of a workspace ontology.',
                               'identifier': True,
                               'name': 'id',
                               'required': True},
                        'title': {'name': 'title', 'slot_uri': 'rdfs:label'}}})

    iri: str = Field(default=..., description="""The ontology IRI, as written in its file.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Ontology', 'OntologyVersion']} })
    label: str = Field(default=..., description="""Short name shown on the pills next to its classes.""", json_schema_extra = { "linkml_meta": {'domain_of': ['OntologyNode', 'Ontology', 'ApiToken']} })
    imports: Optional[list[str]] = Field(default=None, description="""Identifiers of the ontologies whose classes this one builds on.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Ontology'], 'slot_uri': 'owl:imports'} })
    read_only: Optional[bool] = Field(default=False, json_schema_extra = { "linkml_meta": {'domain_of': ['Ontology'], 'ifabsent': 'false'} })
    title: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord', 'PropertyAffordance'], 'slot_uri': 'rdfs:label'} })
    description: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord'], 'slot_uri': 'rdfs:comment'} })
    id: str = Field(default=..., description="""URL-safe identifier, also the file name of a workspace ontology.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class Provenance(ConfiguredBaseModel):
    """
    Attribution metadata for an observation, mask, or ontology edit.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'class_uri': 'prov:Activity',
         'from_schema': 'https://w3id.org/aicewatch/schema'})

    author: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Provenance'], 'slot_uri': 'prov:wasAssociatedWith'} })
    source_type: ProvenanceSourceEnum = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Provenance']} })
    timestamp: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Provenance', 'Observation'], 'slot_uri': 'prov:endedAtTime'} })
    tool_name: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Provenance']} })


class User(Record):
    """
    The account of an observer, reviewer, admin or agent.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema'})

    username: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['User']} })
    display_name: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['User']} })
    email: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['User']} })
    role: RoleEnum = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['User', 'AnnotationInstance', 'IceLayer']} })
    is_agent: Optional[bool] = Field(default=False, json_schema_extra = { "linkml_meta": {'domain_of': ['User'], 'ifabsent': 'boolean(false)'} })
    delegated_by: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['User']} })
    password_hash: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['User']} })
    api_tokens: Optional[list[ApiToken]] = Field(default=None, description="""Agent tokens issued by this user; only digests are stored.""", json_schema_extra = { "linkml_meta": {'domain_of': ['User']} })
    id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class ApiToken(ConfiguredBaseModel):
    """
    A bearer token that lets an agent act for its owner.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema'})

    label: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['OntologyNode', 'Ontology', 'ApiToken']} })
    digest: str = Field(default=..., description="""SHA-256 hex digest of the token.""", json_schema_extra = { "linkml_meta": {'domain_of': ['ApiToken']} })
    created: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['ApiToken']} })


class Form(ConfiguredBaseModel):
    """
    How to read a property of a W3C Web of Things device: its URL and content type. The field names are those of a Thing Description, so a saved form is also valid in one.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'class_uri': 'hctl:Form', 'from_schema': 'https://w3id.org/aicewatch/schema'})

    href: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Form'], 'slot_uri': 'hctl:hasTarget'} })
    contentType: Optional[str] = Field(default="image/jpeg", json_schema_extra = { "linkml_meta": {'domain_of': ['Form'],
         'ifabsent': 'string(image/jpeg)',
         'slot_uri': 'hctl:forContentType'} })
    op: Optional[str] = Field(default="readproperty", json_schema_extra = { "linkml_meta": {'domain_of': ['Form'],
         'ifabsent': 'string(readproperty)',
         'slot_uri': 'hctl:hasOperationType'} })


class PropertyAffordance(ConfiguredBaseModel):
    """
    A readable property of a Thing, such as the latest camera frame.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'class_uri': 'td:PropertyAffordance',
         'from_schema': 'https://w3id.org/aicewatch/schema'})

    name: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['PropertyAffordance',
                       'AcquisitionView',
                       'Cruise',
                       'AnnotationInstance',
                       'ObservationView']} })
    title: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord', 'PropertyAffordance'], 'slot_uri': 'td:title'} })
    readOnly: Optional[bool] = Field(default=True, json_schema_extra = { "linkml_meta": {'domain_of': ['PropertyAffordance'], 'ifabsent': 'True'} })
    forms: list[Form] = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['PropertyAffordance'], 'slot_uri': 'td:hasForm'} })


class HTTPCamera(SensorSource):
    """
    A camera exposing its latest image through one HTTP snapshot URL.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'class_uri': 'td:Thing',
         'from_schema': 'https://w3id.org/aicewatch/schema',
         'slot_usage': {'artifact': {'ifabsent': 'string(image)', 'name': 'artifact'},
                        'description': {'name': 'description',
                                        'slot_uri': 'td:description'},
                        'title': {'name': 'title', 'slot_uri': 'td:title'}}})

    url: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['HTTPCamera', 'HTTPTelemetrySource']} })
    crop: Optional[ImageCrop] = Field(default=None, description="""Where its images were cut from the camera frame, when they are not the full frame.""", json_schema_extra = { "linkml_meta": {'domain_of': ['HTTPCamera', 'ImageArchive', 'WatchedImageFolder']} })
    height_above_sea_m: Optional[float] = Field(default=None, description="""Height of the camera above the sea surface, in metres.""", ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['HTTPCamera'], 'slot_uri': 'aicewatch:heightAboveSea'} })
    origin: str = Field(default="sensor", description="""sensor or filesystem""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord'], 'ifabsent': 'string(sensor)'} })
    artifact: str = Field(default="image", description="""image, telemetry, homography or labels""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord'], 'ifabsent': 'string(image)'} })
    capabilities: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord']} })
    title: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord', 'PropertyAffordance'], 'slot_uri': 'td:title'} })
    description: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord'], 'slot_uri': 'td:description'} })
    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class HTTPTelemetrySource(SensorSource):
    """
    A telemetry endpoint exposing the latest JSON reading over HTTP.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema',
         'slot_usage': {'artifact': {'ifabsent': 'string(telemetry)',
                                     'name': 'artifact'}}})

    url: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['HTTPCamera', 'HTTPTelemetrySource']} })
    origin: str = Field(default="sensor", description="""sensor or filesystem""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord'], 'ifabsent': 'string(sensor)'} })
    artifact: str = Field(default="telemetry", description="""image, telemetry, homography or labels""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord'], 'ifabsent': 'string(telemetry)'} })
    capabilities: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord']} })
    title: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord', 'PropertyAffordance']} })
    description: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord']} })
    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class AISNMEASource(SensorSource):
    """
    An AIS NMEA 0183 receiver stream.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema',
         'slot_usage': {'artifact': {'ifabsent': 'string(telemetry)',
                                     'name': 'artifact'}}})

    address: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['AISNMEASource']} })
    origin: str = Field(default="sensor", description="""sensor or filesystem""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord'], 'ifabsent': 'string(sensor)'} })
    artifact: str = Field(default="telemetry", description="""image, telemetry, homography or labels""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord'], 'ifabsent': 'string(telemetry)'} })
    capabilities: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord']} })
    title: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord', 'PropertyAffordance']} })
    description: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord']} })
    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class ImageArchive(FilesystemSource):
    """
    A folder of images that is complete, imported in one go.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema',
         'slot_usage': {'artifact': {'ifabsent': 'string(image)', 'name': 'artifact'}}})

    crop: Optional[ImageCrop] = Field(default=None, description="""Where its images were cut from the camera frame, when they are not the full frame.""", json_schema_extra = { "linkml_meta": {'domain_of': ['HTTPCamera', 'ImageArchive', 'WatchedImageFolder']} })
    path: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FilesystemSource', 'ObservationView']} })
    origin: str = Field(default="filesystem", description="""sensor or filesystem""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord'], 'ifabsent': 'string(filesystem)'} })
    artifact: str = Field(default="image", description="""image, telemetry, homography or labels""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord'], 'ifabsent': 'string(image)'} })
    capabilities: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord']} })
    title: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord', 'PropertyAffordance']} })
    description: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord']} })
    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class WatchedImageFolder(FilesystemSource):
    """
    A folder that AIceWatch checks for new images.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema',
         'slot_usage': {'artifact': {'ifabsent': 'string(image)', 'name': 'artifact'}}})

    crop: Optional[ImageCrop] = Field(default=None, description="""Where its images were cut from the camera frame, when they are not the full frame.""", json_schema_extra = { "linkml_meta": {'domain_of': ['HTTPCamera', 'ImageArchive', 'WatchedImageFolder']} })
    path: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FilesystemSource', 'ObservationView']} })
    origin: str = Field(default="filesystem", description="""sensor or filesystem""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord'], 'ifabsent': 'string(filesystem)'} })
    artifact: str = Field(default="image", description="""image, telemetry, homography or labels""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord'], 'ifabsent': 'string(image)'} })
    capabilities: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord']} })
    title: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord', 'PropertyAffordance']} })
    description: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord']} })
    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class TelemetryArchive(FilesystemSource):
    """
    A CSV file of timestamped positions that is complete.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema',
         'slot_usage': {'artifact': {'ifabsent': 'string(telemetry)',
                                     'name': 'artifact'}}})

    path: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FilesystemSource', 'ObservationView']} })
    origin: str = Field(default="filesystem", description="""sensor or filesystem""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord'], 'ifabsent': 'string(filesystem)'} })
    artifact: str = Field(default="telemetry", description="""image, telemetry, homography or labels""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord'], 'ifabsent': 'string(telemetry)'} })
    capabilities: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord']} })
    title: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord', 'PropertyAffordance']} })
    description: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord']} })
    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class WatchedTelemetryFile(FilesystemSource):
    """
    A CSV file of timestamped positions that AIceWatch checks for new rows.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema',
         'slot_usage': {'artifact': {'ifabsent': 'string(telemetry)',
                                     'name': 'artifact'}}})

    path: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FilesystemSource', 'ObservationView']} })
    origin: str = Field(default="filesystem", description="""sensor or filesystem""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord'], 'ifabsent': 'string(filesystem)'} })
    artifact: str = Field(default="telemetry", description="""image, telemetry, homography or labels""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord'], 'ifabsent': 'string(telemetry)'} })
    capabilities: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord']} })
    title: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord', 'PropertyAffordance']} })
    description: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord']} })
    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class ImageCrop(ConfiguredBaseModel):
    """
    The part of the camera frame an image was cut from. The image can be smaller than the cut, scaled; a homography made for the full frame is used on the image through this cut.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema'})

    frame_width: int = Field(default=..., description="""Width of the full camera frame, in pixels.""", ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['ImageCrop', 'HomographyArchive']} })
    frame_height: int = Field(default=..., description="""Height of the full camera frame, in pixels.""", ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['ImageCrop', 'HomographyArchive']} })
    x: Optional[int] = Field(default=0, description="""Left edge of the cut, in frame pixels.""", ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['ImageCrop'], 'ifabsent': 'int(0)'} })
    y: Optional[int] = Field(default=0, description="""Top edge of the cut, in frame pixels.""", ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['ImageCrop'], 'ifabsent': 'int(0)'} })
    width: int = Field(default=..., description="""Width of the cut, in frame pixels.""", ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['ImageCrop']} })
    height: int = Field(default=..., description="""Height of the cut, in frame pixels.""", ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['ImageCrop']} })


class HomographyArchive(FilesystemSource):
    """
    A folder with one homography file per image, named after the image. Each maps camera-frame pixels to a top-down canvas, such as one made with a camera and lidar rig.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema',
         'slot_usage': {'artifact': {'ifabsent': 'string(homography)',
                                     'name': 'artifact'}}})

    frame_width: int = Field(default=..., description="""Width of the camera frame the homographies are for, in pixels.""", ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['ImageCrop', 'HomographyArchive']} })
    frame_height: int = Field(default=..., description="""Height of the camera frame the homographies are for, in pixels.""", ge=1, json_schema_extra = { "linkml_meta": {'domain_of': ['ImageCrop', 'HomographyArchive']} })
    to_metres: list[float] = Field(default=..., description="""Row-major 3x3 matrix from the homographies' output (canvas pixels) to sea-plane metres, with x to the right and y pointing away from the camera.""", min_length=9, max_length=9, json_schema_extra = { "linkml_meta": {'domain_of': ['HomographyArchive']} })
    path: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FilesystemSource', 'ObservationView']} })
    origin: str = Field(default="filesystem", description="""sensor or filesystem""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord'], 'ifabsent': 'string(filesystem)'} })
    artifact: str = Field(default="homography", description="""image, telemetry, homography or labels""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord'], 'ifabsent': 'string(homography)'} })
    capabilities: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord']} })
    title: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord', 'PropertyAffordance']} })
    description: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord']} })
    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class LabelValue(ConfiguredBaseModel):
    """
    One pixel value of a label image and the class it stands for.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema'})

    value: int = Field(default=..., ge=0, le=255, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceStatus', 'LabelValue']} })
    class_iri: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['LabelValue', 'AnnotationInstance']} })


class LabelArchive(FilesystemSource):
    """
    A folder with one greyscale PNG per image, named after the image, whose pixel values stand for classes. Values with no class are left out.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema',
         'slot_usage': {'artifact': {'ifabsent': 'string(labels)', 'name': 'artifact'}}})

    value_map: list[LabelValue] = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['LabelArchive']} })
    path: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['FilesystemSource', 'ObservationView']} })
    origin: str = Field(default="filesystem", description="""sensor or filesystem""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord'], 'ifabsent': 'string(filesystem)'} })
    artifact: str = Field(default="labels", description="""image, telemetry, homography or labels""", json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord'], 'ifabsent': 'string(labels)'} })
    capabilities: Optional[list[str]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRecord']} })
    title: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord', 'PropertyAffordance']} })
    description: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord']} })
    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class SourceRegistry(RecordCollection):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema', 'tree_root': True})

    http_cameras: Optional[list[HTTPCamera]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRegistry']} })
    http_telemetry: Optional[list[HTTPTelemetrySource]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRegistry']} })
    ais_nmea: Optional[list[AISNMEASource]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRegistry']} })
    image_archives: Optional[list[ImageArchive]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRegistry']} })
    watched_image_folders: Optional[list[WatchedImageFolder]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRegistry']} })
    telemetry_archives: Optional[list[TelemetryArchive]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRegistry']} })
    watched_telemetry_files: Optional[list[WatchedTelemetryFile]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRegistry']} })
    homography_archives: Optional[list[HomographyArchive]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRegistry']} })
    label_archives: Optional[list[LabelArchive]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['SourceRegistry']} })


class Acquisition(Record):
    """
    One way a cruise obtains observations: an image source, an optional telemetry source, and how images are taken from the source. A cruise can own several.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'abstract': True, 'from_schema': 'https://w3id.org/aicewatch/schema'})

    cruise: str = Field(default=..., description="""Name of the cruise that owns this acquisition.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition', 'Observation']} })
    image_source_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition', 'RectificationSpec']} })
    telemetry_source_id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition']} })
    views: Optional[list[AcquisitionView]] = Field(default=None, description="""Image sources whose images line up with the main ones, shown as views of each observation under the names given here.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition', 'Observation']} })
    homography_source_id: Optional[str] = Field(default=None, description="""The source of a homography for each image.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition']} })
    label_source_id: Optional[str] = Field(default=None, description="""The source of a label image for each image, split into layers.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition']} })
    split_label_masks: Optional[bool] = Field(default=False, description="""Split each imported label mask into separate regions with the Watershed tool before saving them as layers.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition'], 'ifabsent': 'boolean(false)'} })
    id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class AcquisitionView(ConfiguredBaseModel):
    """
    An image source an acquisition takes views from, and the name the view goes by above the image. The name is the acquisition's choice; the source keeps its own title.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema'})

    source_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['AcquisitionView', 'RectificationSpec', 'ObservationView']} })
    name: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['PropertyAffordance',
                       'AcquisitionView',
                       'Cruise',
                       'AnnotationInstance',
                       'ObservationView']} })


class ImmediateAcquisition(Acquisition):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'abstract': True, 'from_schema': 'https://w3id.org/aicewatch/schema'})

    cruise: str = Field(default=..., description="""Name of the cruise that owns this acquisition.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition', 'Observation']} })
    image_source_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition', 'RectificationSpec']} })
    telemetry_source_id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition']} })
    views: Optional[list[AcquisitionView]] = Field(default=None, description="""Image sources whose images line up with the main ones, shown as views of each observation under the names given here.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition', 'Observation']} })
    homography_source_id: Optional[str] = Field(default=None, description="""The source of a homography for each image.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition']} })
    label_source_id: Optional[str] = Field(default=None, description="""The source of a label image for each image, split into layers.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition']} })
    split_label_masks: Optional[bool] = Field(default=False, description="""Split each imported label mask into separate regions with the Watershed tool before saving them as layers.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition'], 'ifabsent': 'boolean(false)'} })
    id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class ContinuousAcquisition(Acquisition):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'abstract': True, 'from_schema': 'https://w3id.org/aicewatch/schema'})

    start_at: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ContinuousAcquisition']} })
    interval_s: int = Field(default=..., ge=2, json_schema_extra = { "linkml_meta": {'domain_of': ['ContinuousAcquisition']} })
    enabled: Optional[bool] = Field(default=False, json_schema_extra = { "linkml_meta": {'domain_of': ['ContinuousAcquisition'], 'ifabsent': 'boolean(false)'} })
    cruise: str = Field(default=..., description="""Name of the cruise that owns this acquisition.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition', 'Observation']} })
    image_source_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition', 'RectificationSpec']} })
    telemetry_source_id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition']} })
    views: Optional[list[AcquisitionView]] = Field(default=None, description="""Image sources whose images line up with the main ones, shown as views of each observation under the names given here.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition', 'Observation']} })
    homography_source_id: Optional[str] = Field(default=None, description="""The source of a homography for each image.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition']} })
    label_source_id: Optional[str] = Field(default=None, description="""The source of a label image for each image, split into layers.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition']} })
    split_label_masks: Optional[bool] = Field(default=False, description="""Split each imported label mask into separate regions with the Watershed tool before saving them as layers.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition'], 'ifabsent': 'boolean(false)'} })
    id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class CreateNow(ImmediateAcquisition):
    """
    Create one observation from the latest camera image.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema'})

    cruise: str = Field(default=..., description="""Name of the cruise that owns this acquisition.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition', 'Observation']} })
    image_source_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition', 'RectificationSpec']} })
    telemetry_source_id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition']} })
    views: Optional[list[AcquisitionView]] = Field(default=None, description="""Image sources whose images line up with the main ones, shown as views of each observation under the names given here.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition', 'Observation']} })
    homography_source_id: Optional[str] = Field(default=None, description="""The source of a homography for each image.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition']} })
    label_source_id: Optional[str] = Field(default=None, description="""The source of a label image for each image, split into layers.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition']} })
    split_label_masks: Optional[bool] = Field(default=False, description="""Split each imported label mask into separate regions with the Watershed tool before saving them as layers.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition'], 'ifabsent': 'boolean(false)'} })
    id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class ImportAll(ImmediateAcquisition):
    """
    Create observations for every image in an archive.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema'})

    cruise: str = Field(default=..., description="""Name of the cruise that owns this acquisition.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition', 'Observation']} })
    image_source_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition', 'RectificationSpec']} })
    telemetry_source_id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition']} })
    views: Optional[list[AcquisitionView]] = Field(default=None, description="""Image sources whose images line up with the main ones, shown as views of each observation under the names given here.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition', 'Observation']} })
    homography_source_id: Optional[str] = Field(default=None, description="""The source of a homography for each image.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition']} })
    label_source_id: Optional[str] = Field(default=None, description="""The source of a label image for each image, split into layers.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition']} })
    split_label_masks: Optional[bool] = Field(default=False, description="""Split each imported label mask into separate regions with the Watershed tool before saving them as layers.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition'], 'ifabsent': 'boolean(false)'} })
    id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class CreateEvery(ContinuousAcquisition):
    """
    Create one observation from the latest camera image at every interval.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema'})

    start_at: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ContinuousAcquisition']} })
    interval_s: int = Field(default=..., ge=2, json_schema_extra = { "linkml_meta": {'domain_of': ['ContinuousAcquisition']} })
    enabled: Optional[bool] = Field(default=False, json_schema_extra = { "linkml_meta": {'domain_of': ['ContinuousAcquisition'], 'ifabsent': 'boolean(false)'} })
    cruise: str = Field(default=..., description="""Name of the cruise that owns this acquisition.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition', 'Observation']} })
    image_source_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition', 'RectificationSpec']} })
    telemetry_source_id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition']} })
    views: Optional[list[AcquisitionView]] = Field(default=None, description="""Image sources whose images line up with the main ones, shown as views of each observation under the names given here.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition', 'Observation']} })
    homography_source_id: Optional[str] = Field(default=None, description="""The source of a homography for each image.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition']} })
    label_source_id: Optional[str] = Field(default=None, description="""The source of a label image for each image, split into layers.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition']} })
    split_label_masks: Optional[bool] = Field(default=False, description="""Split each imported label mask into separate regions with the Watershed tool before saving them as layers.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition'], 'ifabsent': 'boolean(false)'} })
    id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class Watch(ContinuousAcquisition):
    """
    Create observations for new images in a folder, checking it at every interval.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema'})

    start_at: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['ContinuousAcquisition']} })
    interval_s: int = Field(default=..., ge=2, json_schema_extra = { "linkml_meta": {'domain_of': ['ContinuousAcquisition']} })
    enabled: Optional[bool] = Field(default=False, json_schema_extra = { "linkml_meta": {'domain_of': ['ContinuousAcquisition'], 'ifabsent': 'boolean(false)'} })
    cruise: str = Field(default=..., description="""Name of the cruise that owns this acquisition.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition', 'Observation']} })
    image_source_id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition', 'RectificationSpec']} })
    telemetry_source_id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition']} })
    views: Optional[list[AcquisitionView]] = Field(default=None, description="""Image sources whose images line up with the main ones, shown as views of each observation under the names given here.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition', 'Observation']} })
    homography_source_id: Optional[str] = Field(default=None, description="""The source of a homography for each image.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition']} })
    label_source_id: Optional[str] = Field(default=None, description="""The source of a label image for each image, split into layers.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition']} })
    split_label_masks: Optional[bool] = Field(default=False, description="""Split each imported label mask into separate regions with the Watershed tool before saving them as layers.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition'], 'ifabsent': 'boolean(false)'} })
    id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class AcquisitionRegistry(RecordCollection):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema', 'tree_root': True})

    create_now: Optional[list[CreateNow]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['AcquisitionRegistry']} })
    import_all: Optional[list[ImportAll]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['AcquisitionRegistry']} })
    create_every: Optional[list[CreateEvery]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['AcquisitionRegistry']} })
    watch: Optional[list[Watch]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['AcquisitionRegistry']} })


class UserRegistry(RecordCollection):
    """
    The user accounts of a workspace.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema'})

    users: Optional[list[User]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['UserRegistry']} })


class OntologyNodeCollection(RecordCollection):
    """
    The classes of a workspace, as a tree.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema'})

    nodes: Optional[list[OntologyNode]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['OntologyNodeCollection']} })


class Cruise(Record):
    """
    A ship voyage or campaign, and the folder that holds its images.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema'})

    name: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['PropertyAffordance',
                       'AcquisitionView',
                       'Cruise',
                       'AnnotationInstance',
                       'ObservationView']} })
    folder: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Cruise']} })
    notes: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Cruise', 'IceWatchParams']} })
    id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class AnnotationInstance(Record):
    """
    One labelled region of an image, with its classes, its role and the PNG file of its mask.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema'})

    instance_id: int = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['AnnotationInstance']} })
    class_name: str = Field(default=..., description="""The region's first label: the class that gives the region its colour.""", json_schema_extra = { "linkml_meta": {'domain_of': ['AnnotationInstance', 'LabelPixelCount']} })
    class_iri: Optional[str] = Field(default=None, description="""IRI of the class in `class_name`.""", json_schema_extra = { "linkml_meta": {'domain_of': ['LabelValue', 'AnnotationInstance']} })
    qualifiers: Optional[list[str]] = Field(default=None, description="""Further labels for the same region, by class name, such as a form for a region labelled with a stage of development, or a surface feature.""", json_schema_extra = { "linkml_meta": {'domain_of': ['AnnotationInstance']} })
    name: Optional[str] = Field(default=None, description="""The layer's name, which the annotator can change.""", json_schema_extra = { "linkml_meta": {'domain_of': ['PropertyAffordance',
                       'AcquisitionView',
                       'Cruise',
                       'AnnotationInstance',
                       'ObservationView']} })
    role: Optional[str] = Field(default="primary", description="""The IceWatch category of the layer's ice: primary, secondary or tertiary, or other for ice outside the three categories (under 1/10, or a fourth type), which can give the TH and OT types.""", json_schema_extra = { "linkml_meta": {'domain_of': ['User', 'AnnotationInstance', 'IceLayer'],
         'ifabsent': 'string(primary)'} })
    mask_path: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['AnnotationInstance']} })
    source: Optional[str] = Field(default="manual", json_schema_extra = { "linkml_meta": {'domain_of': ['AnnotationInstance',
                       'RectificationSpec',
                       'IceConcentrationResult'],
         'ifabsent': 'string(manual)'} })
    provenance: Optional[Provenance] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['AnnotationInstance', 'Observation']} })
    id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class ReferenceMarker(ConfiguredBaseModel):
    """
    A rectangle of known size seen in an image, used to find the image-to-sea homography. Corners are given in image pixels, in order around the rectangle; the first corner becomes the origin and the edge from corner 1 to 2 the x axis.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema'})

    corners: list[float] = Field(default=..., description="""x1, y1, x2, y2, x3, y3, x4, y4 in image pixels.""", min_length=8, max_length=8, json_schema_extra = { "linkml_meta": {'domain_of': ['ReferenceMarker']} })
    width_m: float = Field(default=..., description="""Length of the edge from corner 1 to corner 2, in metres.""", ge=0.01, json_schema_extra = { "linkml_meta": {'domain_of': ['ReferenceMarker']} })
    length_m: float = Field(default=..., description="""Length of the edge from corner 2 to corner 3, in metres.""", ge=0.01, json_schema_extra = { "linkml_meta": {'domain_of': ['ReferenceMarker']} })
    height_m: Optional[float] = Field(default=0.0, description="""Height of the marker above the sea surface, in metres (0 when it lies on the water or ice).""", ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['ReferenceMarker'], 'ifabsent': 'float(0.0)'} })
    camera_height_m: Optional[float] = Field(default=None, description="""Height of the camera above the sea surface, in metres. Needed when height_m is above 0.""", ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['ReferenceMarker']} })


class RectificationSpec(ConfiguredBaseModel):
    """
    Homography from image pixels to metres on the sea plane, and where it came from: extracted from a reference marker in an image, or imported from a homography file.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema'})

    source: RectificationSourceEnum = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['AnnotationInstance',
                       'RectificationSpec',
                       'IceConcentrationResult']} })
    matrix: list[float] = Field(default=..., description="""Row-major 3x3 homography, image pixels to sea-plane metres.""", min_length=9, max_length=9, json_schema_extra = { "linkml_meta": {'domain_of': ['RectificationSpec']} })
    marker: Optional[ReferenceMarker] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['RectificationSpec']} })
    reference_observation: Optional[str] = Field(default=None, description="""Observation whose image was used to establish the rectification.""", json_schema_extra = { "linkml_meta": {'domain_of': ['RectificationSpec']} })
    registry_id: Optional[str] = Field(default=None, description="""ID of the reusable rectification library entry, when attached from the registry.""", json_schema_extra = { "linkml_meta": {'domain_of': ['RectificationSpec']} })
    reference_image_width: Optional[int] = Field(default=None, description="""Reference image width in pixels at calibration time.""", json_schema_extra = { "linkml_meta": {'domain_of': ['RectificationSpec']} })
    reference_image_height: Optional[int] = Field(default=None, description="""Reference image height in pixels at calibration time.""", json_schema_extra = { "linkml_meta": {'domain_of': ['RectificationSpec']} })
    image_source_id: Optional[str] = Field(default=None, description="""The image source (camera) whose images the homography fits.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition', 'RectificationSpec']} })
    file_name: Optional[str] = Field(default=None, description="""Name of the homography file it was imported from.""", json_schema_extra = { "linkml_meta": {'domain_of': ['RectificationSpec']} })
    source_id: Optional[str] = Field(default=None, description="""The homography source it was read from, for an archive or a feed.""", json_schema_extra = { "linkml_meta": {'domain_of': ['AcquisitionView', 'RectificationSpec', 'ObservationView']} })


class SavedRectification(NamedRecord):
    """
    A named rectification in the workspace library, with the observation it was made on. Observations use it by keeping a copy of its spec with its id.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema',
         'slot_usage': {'id': {'identifier': True, 'name': 'id', 'required': True}}})

    reference_cruise: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['SavedRectification']} })
    reference_stem: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['SavedRectification']} })
    spec: RectificationSpec = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['SavedRectification']} })
    title: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord', 'PropertyAffordance']} })
    description: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['NamedRecord']} })
    id: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class RectificationRegistry(RecordCollection):
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema', 'tree_root': True})

    rectifications: Optional[list[SavedRectification]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['RectificationRegistry']} })


class LabelPixelCount(ConfiguredBaseModel):
    """
    Pixel count for one ontology class inside an observation.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema'})

    class_name: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['AnnotationInstance', 'LabelPixelCount']} })
    pixel_count: int = Field(default=..., ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['LabelPixelCount']} })


class IceConcentrationResult(ConfiguredBaseModel):
    """
    Quantitative ice concentration computed from labelled masks.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema'})

    concentration: float = Field(default=..., ge=0.0, le=1.0, json_schema_extra = { "linkml_meta": {'domain_of': ['IceConcentrationResult', 'IceLayer']} })
    ice_pixels: int = Field(default=..., ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['IceConcentrationResult']} })
    water_pixels: int = Field(default=..., ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['IceConcentrationResult']} })
    total_pixels: int = Field(default=..., ge=0, json_schema_extra = { "linkml_meta": {'domain_of': ['IceConcentrationResult']} })
    label_breakdown: Optional[list[LabelPixelCount]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['IceConcentrationResult']} })
    source: Optional[str] = Field(default="instance_masks", json_schema_extra = { "linkml_meta": {'domain_of': ['AnnotationInstance',
                       'RectificationSpec',
                       'IceConcentrationResult'],
         'ifabsent': 'string(instance_masks)'} })


class IceLayer(Record):
    """
    One ice layer (primary, secondary, or tertiary) in IceWatch coding.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema'})

    role: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['User', 'AnnotationInstance', 'IceLayer']} })
    concentration: Optional[int] = Field(default=None, ge=0, le=10, json_schema_extra = { "linkml_meta": {'domain_of': ['IceConcentrationResult', 'IceLayer']} })
    stage_of_dev: Optional[StageOfDevEnum] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['IceLayer']} })
    thickness_cm: Optional[int] = Field(default=None, ge=0, le=500, json_schema_extra = { "linkml_meta": {'domain_of': ['IceLayer']} })
    floe_size: Optional[FloeSizeEnum] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['IceLayer']} })
    id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class IceWatchParams(ConfiguredBaseModel):
    """
    IceWatch protocol observation parameters.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema'})

    total_ice_conc: Optional[int] = Field(default=None, ge=0, le=10, json_schema_extra = { "linkml_meta": {'domain_of': ['IceWatchParams']} })
    open_water_char: Optional[OpenWaterCharEnum] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['IceWatchParams']} })
    layers: Optional[list[IceLayer]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['IceWatchParams']} })
    thick_ice_type: Optional[StageOfDevEnum] = Field(default=None, description="""TH, the thickest ice type in the scene that covers less than 1/10.""", json_schema_extra = { "linkml_meta": {'domain_of': ['IceWatchParams']} })
    thin_ice_type: Optional[StageOfDevEnum] = Field(default=None, description="""OT, one other thin ice type that covers less than 1/10.""", json_schema_extra = { "linkml_meta": {'domain_of': ['IceWatchParams']} })
    reconcile_by: Optional[ReconcileRuleEnum] = Field(default=None, description="""How a category's stage and form are chosen from the masks when its layers have different ones. Unset means by largest area.""", json_schema_extra = { "linkml_meta": {'domain_of': ['IceWatchParams']} })
    notes: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Cruise', 'IceWatchParams']} })


class Observation(Record):
    """
    Everything saved about one image besides the mask pixels, such as its time, position, layers, IceWatch parameters and who made it.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema'})

    stem: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Observation']} })
    cruise: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition', 'Observation']} })
    timestamp: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Provenance', 'Observation'], 'slot_uri': 'dcterms:created'} })
    lat: Optional[float] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Observation'], 'slot_uri': 'geo:lat'} })
    lon: Optional[float] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Observation'], 'slot_uri': 'geo:long'} })
    heading: Optional[float] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Observation']} })
    speed: Optional[float] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Observation']} })
    system: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Observation'], 'slot_uri': 'prov:wasGeneratedBy'} })
    image_path: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Observation']} })
    rectified_path: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Observation']} })
    rectification: Optional[RectificationSpec] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Observation']} })
    frame: Optional[ImageCrop] = Field(default=None, description="""Where the image was cut from the camera frame, copied from its source.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Observation']} })
    views: Optional[list[ObservationView]] = Field(default=None, description="""Other images of the same moment that line up with this one.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Acquisition', 'Observation']} })
    annotations: Optional[list[AnnotationInstance]] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Observation']} })
    ice_concentration: Optional[IceConcentrationResult] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Observation']} })
    icewatch_params: Optional[IceWatchParams] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Observation']} })
    provenance: Optional[Provenance] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['AnnotationInstance', 'Observation']} })
    ontologies: Optional[list[OntologyVersion]] = Field(default=None, description="""The ontologies whose classes the annotations use, at the version they had when the annotations were saved, so a class stays traceable after its ontology changes.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Observation']} })
    id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['Record']} })


class ObservationView(ConfiguredBaseModel):
    """
    Another image of the same moment that lines up with the observation's image, such as the photo with drops marked.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema'})

    name: str = Field(default=..., json_schema_extra = { "linkml_meta": {'domain_of': ['PropertyAffordance',
                       'AcquisitionView',
                       'Cruise',
                       'AnnotationInstance',
                       'ObservationView']} })
    source_id: Optional[str] = Field(default=None, json_schema_extra = { "linkml_meta": {'domain_of': ['AcquisitionView', 'RectificationSpec', 'ObservationView']} })
    path: str = Field(default=..., description="""Path of the view's image file.""", json_schema_extra = { "linkml_meta": {'domain_of': ['FilesystemSource', 'ObservationView']} })


class OntologyVersion(ConfiguredBaseModel):
    """
    One ontology, at the version an observation's annotations were saved with.
    """
    linkml_meta: ClassVar[LinkMLMeta] = LinkMLMeta({'from_schema': 'https://w3id.org/aicewatch/schema'})

    ontology_id: str = Field(default=..., description="""Identifier of the ontology.""", json_schema_extra = { "linkml_meta": {'domain_of': ['OntologyNode', 'OntologyVersion']} })
    iri: Optional[str] = Field(default=None, description="""The ontology IRI.""", json_schema_extra = { "linkml_meta": {'domain_of': ['Ontology', 'OntologyVersion']} })
    version: Optional[str] = Field(default=None, description="""The commit that last changed a workspace ontology's file, or the AIceWatch version that ships a read-only ontology.""", json_schema_extra = { "linkml_meta": {'domain_of': ['OntologyVersion']} })


# Model rebuild
# see https://pydantic-docs.helpmanual.io/usage/models/#rebuilding-a-model
Record.model_rebuild()
NamedRecord.model_rebuild()
TreeRecord.model_rebuild()
Edge.model_rebuild()
RecordCollection.model_rebuild()
SourceRecord.model_rebuild()
SourceStatus.model_rebuild()
SensorSource.model_rebuild()
FilesystemSource.model_rebuild()
OntologyNode.model_rebuild()
Ontology.model_rebuild()
Provenance.model_rebuild()
User.model_rebuild()
ApiToken.model_rebuild()
Form.model_rebuild()
PropertyAffordance.model_rebuild()
HTTPCamera.model_rebuild()
HTTPTelemetrySource.model_rebuild()
AISNMEASource.model_rebuild()
ImageArchive.model_rebuild()
WatchedImageFolder.model_rebuild()
TelemetryArchive.model_rebuild()
WatchedTelemetryFile.model_rebuild()
ImageCrop.model_rebuild()
HomographyArchive.model_rebuild()
LabelValue.model_rebuild()
LabelArchive.model_rebuild()
SourceRegistry.model_rebuild()
Acquisition.model_rebuild()
AcquisitionView.model_rebuild()
ImmediateAcquisition.model_rebuild()
ContinuousAcquisition.model_rebuild()
CreateNow.model_rebuild()
ImportAll.model_rebuild()
CreateEvery.model_rebuild()
Watch.model_rebuild()
AcquisitionRegistry.model_rebuild()
UserRegistry.model_rebuild()
OntologyNodeCollection.model_rebuild()
Cruise.model_rebuild()
AnnotationInstance.model_rebuild()
ReferenceMarker.model_rebuild()
RectificationSpec.model_rebuild()
SavedRectification.model_rebuild()
RectificationRegistry.model_rebuild()
LabelPixelCount.model_rebuild()
IceConcentrationResult.model_rebuild()
IceLayer.model_rebuild()
IceWatchParams.model_rebuild()
Observation.model_rebuild()
ObservationView.model_rebuild()
OntologyVersion.model_rebuild()
