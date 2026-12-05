import re
from datetime import datetime
from typing import Any, Literal
from xml.parsers import expat

from pydantic import AliasChoices, BaseModel, ConfigDict, Field, field_validator, model_validator


def clean_required_text(value: str) -> str:
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("must not be blank")
    return cleaned


def clean_optional_text(value: str | None) -> str | None:
    return None if value is None else clean_required_text(value)


class OrmModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


VALID_USER_ROLES = {"admin", "engineer", "viewer"}


def clean_email(value: str) -> str:
    cleaned = value.strip().lower()
    if len(cleaned) < 3 or "@" not in cleaned or " " in cleaned:
        raise ValueError("must be a valid email address")
    return cleaned


def clean_role(value: str) -> str:
    if value not in VALID_USER_ROLES:
        raise ValueError("must be one of: " + ", ".join(sorted(VALID_USER_ROLES)))
    return value


class LoginRequest(BaseModel):
    email: str
    password: str


class UserCreate(BaseModel):
    email: str
    name: str
    password: str = Field(min_length=8, max_length=72)
    role: str = "engineer"

    @field_validator("email")
    @classmethod
    def _email(cls, value: str) -> str:
        return clean_email(value)

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        return clean_required_text(value)

    @field_validator("role")
    @classmethod
    def _role(cls, value: str) -> str:
        return clean_role(value)


class UserUpdate(BaseModel):
    name: str | None = None
    password: str | None = Field(default=None, min_length=8, max_length=72)
    role: str | None = None
    is_active: bool | None = None

    @field_validator("name")
    @classmethod
    def _name(cls, value: str | None) -> str | None:
        return clean_optional_text(value)

    @field_validator("role")
    @classmethod
    def _role(cls, value: str | None) -> str | None:
        return None if value is None else clean_role(value)


class UserRead(OrmModel):
    id: str
    email: str
    name: str
    role: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class ChangeEventRead(OrmModel):
    id: str
    project_id: str | None = None
    object_type: str
    object_id: str
    action: str
    summary: str
    actor: str | None
    created_at: datetime


class ProjectCreate(BaseModel):
    name: str
    description: str | None = None
    owner: str | None = None
    part_name_prefix: str | None = None


class ProjectUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    owner: str | None = None
    part_name_prefix: str | None = None


class ProjectRead(ProjectCreate, OrmModel):
    id: str
    restricted: bool = False
    created_at: datetime
    updated_at: datetime
    part_name_next_sequence: int = 1


class FluidSystemCreate(BaseModel):
    name: str
    fluid: str | None = None
    description: str | None = None


class FluidSystemUpdate(BaseModel):
    name: str | None = None
    fluid: str | None = None
    description: str | None = None


class FluidSystemRead(FluidSystemCreate, OrmModel):
    id: str
    project_id: str
    created_at: datetime
    updated_at: datetime


class PartCreate(BaseModel):
    part_number: str
    revision: str | None = None
    description: str
    manufacturer: str | None = None
    part_type: str
    source_type: str = "internal"
    material: str | None = None
    pressure_rating_bar: float | None = None
    temperature_min_c: float | None = None
    temperature_max_c: float | None = None
    cv: float | None = None
    mass_kg: float | None = None
    dimensions: dict[str, Any] = Field(default_factory=dict)
    certification_status: str = "unreviewed"
    qualification_status: str = "unqualified"
    lifecycle_status: str = "draft"
    preferred: bool = False
    notes: str | None = None
    metadata: dict[str, Any] = Field(
        default_factory=dict, validation_alias=AliasChoices("metadata", "metadata_")
    )

    @field_validator("part_number", "description", "part_type")
    @classmethod
    def _required_text(cls, value: str) -> str:
        return clean_required_text(value)

    @field_validator("source_type")
    @classmethod
    def _source_type(cls, value: str) -> str:
        from app.services.catalog import SOURCE_TYPES

        if value not in SOURCE_TYPES:
            raise ValueError("must be one of: " + ", ".join(sorted(SOURCE_TYPES)))
        return value

    @field_validator("lifecycle_status")
    @classmethod
    def _lifecycle(cls, value: str) -> str:
        from app.services.catalog import LIFECYCLE_STATUSES

        if value not in LIFECYCLE_STATUSES:
            raise ValueError("must be one of: " + ", ".join(sorted(LIFECYCLE_STATUSES)))
        return value

    @field_validator("qualification_status")
    @classmethod
    def _qualification(cls, value: str) -> str:
        from app.services.catalog import QUALIFICATION_STATUSES

        if value not in QUALIFICATION_STATUSES:
            raise ValueError("must be one of: " + ", ".join(sorted(QUALIFICATION_STATUSES)))
        return value

    @field_validator("certification_status")
    @classmethod
    def _certification(cls, value: str) -> str:
        from app.services.catalog import CERTIFICATION_STATUSES

        if value not in CERTIFICATION_STATUSES:
            raise ValueError("must be one of: " + ", ".join(sorted(CERTIFICATION_STATUSES)))
        return value

    @model_validator(mode="after")
    def _active_when_qualified(self) -> "PartCreate":
        if self.lifecycle_status == "draft" and (
            self.preferred or self.qualification_status == "qualified"
        ):
            self.lifecycle_status = "active"
        return self


class PartUpdate(BaseModel):
    part_number: str | None = None
    revision: str | None = None
    description: str | None = None
    manufacturer: str | None = None
    part_type: str | None = None
    source_type: str | None = None
    material: str | None = None
    pressure_rating_bar: float | None = None
    temperature_min_c: float | None = None
    temperature_max_c: float | None = None
    cv: float | None = None
    mass_kg: float | None = None
    dimensions: dict[str, Any] | None = None
    certification_status: str | None = None
    qualification_status: str | None = None
    lifecycle_status: str | None = None
    preferred: bool | None = None
    notes: str | None = None
    metadata: dict[str, Any] | None = Field(
        default=None, validation_alias=AliasChoices("metadata", "metadata_")
    )

    @field_validator("part_number", "description", "part_type")
    @classmethod
    def _required_text(cls, value: str | None) -> str | None:
        return clean_optional_text(value)

    @field_validator("source_type")
    @classmethod
    def _source_type(cls, value: str | None) -> str | None:
        from app.services.catalog import SOURCE_TYPES

        if value is None:
            return None
        if value not in SOURCE_TYPES:
            raise ValueError("must be one of: " + ", ".join(sorted(SOURCE_TYPES)))
        return value

    @field_validator("lifecycle_status")
    @classmethod
    def _lifecycle(cls, value: str | None) -> str | None:
        from app.services.catalog import LIFECYCLE_STATUSES

        if value is None:
            return None
        if value not in LIFECYCLE_STATUSES:
            raise ValueError("must be one of: " + ", ".join(sorted(LIFECYCLE_STATUSES)))
        return value

    @field_validator("qualification_status")
    @classmethod
    def _qualification(cls, value: str | None) -> str | None:
        from app.services.catalog import QUALIFICATION_STATUSES

        if value is None:
            return None
        if value not in QUALIFICATION_STATUSES:
            raise ValueError("must be one of: " + ", ".join(sorted(QUALIFICATION_STATUSES)))
        return value

    @field_validator("certification_status")
    @classmethod
    def _certification(cls, value: str | None) -> str | None:
        from app.services.catalog import CERTIFICATION_STATUSES

        if value is None:
            return None
        if value not in CERTIFICATION_STATUSES:
            raise ValueError("must be one of: " + ", ".join(sorted(CERTIFICATION_STATUSES)))
        return value


class PartRead(PartCreate, OrmModel):
    id: str
    created_at: datetime
    updated_at: datetime
    completeness: int = 0
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        validation_alias="metadata_",
        serialization_alias="metadata",
    )


class CatalogSettingsRead(OrmModel):
    prefix: str
    sequence_padding: int
    next_sequence: int
    part_types: list[str]


class CatalogSettingsUpdate(BaseModel):
    prefix: str | None = None
    sequence_padding: int | None = Field(default=None, ge=1, le=8)
    next_sequence: int | None = Field(default=None, ge=1)
    part_types: list[str] | None = None

    @field_validator("prefix")
    @classmethod
    def _prefix(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("must not be blank")
        if any(ch.isspace() for ch in cleaned):
            raise ValueError("must not contain spaces")
        return cleaned


class GeneratePartNameRequest(BaseModel):
    project_id: str | None = None


class GeneratePartNameRead(BaseModel):
    part_number: str


class CatalogDocumentRead(OrmModel):
    id: str
    part_id: str
    title: str
    kind: str
    original_filename: str
    content_type: str
    size_bytes: int
    source_url: str | None = None
    uploaded_by: str | None = None
    created_at: datetime
    updated_at: datetime


class PartUsageComponentRead(OrmModel):
    id: str
    tag: str
    quantity: int
    diagram_id: str
    diagram_name: str
    system_id: str
    system_name: str
    project_id: str
    project_name: str


class PartUsageBomRead(OrmModel):
    id: str
    diagram_id: str
    revision: int
    status: str


class PartUsageDrawingItemRead(BaseModel):
    sheet_id: str
    item_id: str
    tag: str | None
    zone: str | None
    dnp: bool
    drawing_id: str
    drawing_number: str
    drawing_title: str
    sheet_no: int
    project_id: str


class PartUsageRead(BaseModel):
    components: list[PartUsageComponentRead]
    bom_snapshots: list[PartUsageBomRead]
    drawing_items: list[PartUsageDrawingItemRead] = []


# Symbols are rendered via dangerouslySetInnerHTML, so the markup is checked
# against an allowlist of inert SVG drawing elements and attributes; anything
# else (scripts, embeds, HTML, SMIL, event handlers, external references) is
# rejected. Names are compared lowercased because the HTML parser that renders
# the markup is case-insensitive.
_SVG_ALLOWED_ELEMENTS = frozenset(
    {
        "g", "path", "line", "polyline", "polygon", "rect", "circle", "ellipse",
        "text", "tspan", "defs", "use", "title", "desc", "marker", "clippath",
        "lineargradient", "radialgradient", "stop", "symbol",
    }
)  # fmt: skip
# Presentation properties, allowed both as attributes and inside style="".
_SVG_PRESENTATION_PROPERTIES = frozenset(
    {
        "fill", "fill-opacity", "fill-rule", "stroke", "stroke-width", "stroke-opacity",
        "stroke-linecap", "stroke-linejoin", "stroke-miterlimit", "stroke-dasharray",
        "stroke-dashoffset", "opacity", "color", "display", "visibility", "vector-effect",
        "clip-path", "clip-rule", "marker-start", "marker-mid", "marker-end", "stop-color",
        "stop-opacity", "font-family", "font-size", "font-weight", "font-style",
        "font-variant", "text-anchor", "dominant-baseline", "alignment-baseline",
        "baseline-shift", "letter-spacing", "word-spacing", "text-decoration",
        "paint-order", "shape-rendering", "text-rendering", "writing-mode",
    }
)  # fmt: skip
_SVG_ALLOWED_ATTRIBUTES = _SVG_PRESENTATION_PROPERTIES | {
    "id", "class", "style", "transform", "xml:space", "d", "x", "y", "x1", "y1", "x2",
    "y2", "cx", "cy", "r", "rx", "ry", "fx", "fy", "fr", "width", "height", "points",
    "pathlength", "dx", "dy", "rotate", "textlength", "lengthadjust", "viewbox",
    "preserveaspectratio", "refx", "refy", "markerwidth", "markerheight", "markerunits",
    "orient", "gradientunits", "gradienttransform", "spreadmethod", "offset",
    "clippathunits", "href", "xlink:href",
}  # fmt: skip
_SVG_NAMESPACES = {
    "xmlns": "http://www.w3.org/2000/svg",
    "xmlns:xlink": "http://www.w3.org/1999/xlink",
}
_SVG_FRAGMENT_HREF = re.compile(r"#[\w.:-]+")
_SVG_URL_REFERENCE = re.compile(r"url\(['\"]?([^)'\"]*)")
_SVG_UNSAFE_VALUE = ("javascript:", "vbscript:", "data:", "expression(", "\\", "/*", "<", "@")


def _check_svg_value(name: str, value: str) -> None:
    compact = re.sub(r"\s+", "", value.lower())
    if any(token in compact for token in _SVG_UNSAFE_VALUE):
        raise ValueError(f"SVG attribute {name} has an unsafe value")
    for target in _SVG_URL_REFERENCE.findall(compact):
        if not _SVG_FRAGMENT_HREF.fullmatch(target):
            raise ValueError(f"SVG attribute {name} may only reference #fragments")


def _check_svg_attribute(element: str, raw_name: str, value: str) -> None:
    name = raw_name.lower()
    if name in _SVG_NAMESPACES:
        if value.strip() != _SVG_NAMESPACES[name]:
            raise ValueError(f"SVG namespace {raw_name} is not allowed")
        return
    if name not in _SVG_ALLOWED_ATTRIBUTES:
        raise ValueError(f"SVG attribute {raw_name} on <{element}> is not allowed")
    if name in ("href", "xlink:href"):
        if not _SVG_FRAGMENT_HREF.fullmatch(value.strip()):
            raise ValueError(f"SVG attribute {raw_name} may only reference a #fragment")
        return
    _check_svg_value(raw_name, value)
    if name == "style":
        for declaration in value.split(";"):
            if not declaration.strip():
                continue
            prop, _, _ = declaration.partition(":")
            if prop.strip().lower() not in _SVG_PRESENTATION_PROPERTIES:
                raise ValueError(f"SVG style property {prop.strip()} is not allowed")


def _reject_svg_construct(*_args: object) -> None:
    raise ValueError("SVG markup must not contain comments, CDATA, or processing instructions")


def clean_symbol_svg(value: str) -> str:
    """Accept only inert SVG drawing markup; the API is the trust boundary.

    The value is an SVG fragment (the inner markup of a symbol). It must parse as
    well-formed XML inside a wrapper root and use only allowlisted elements and
    attributes. Comments, CDATA and processing instructions are rejected because
    the HTML parser that renders the markup reads them differently than XML does.
    """
    cleaned = value.strip()
    if not cleaned:
        raise ValueError("must not be blank")
    seen_wrapper = False

    def start_element(name: str, attributes: dict[str, str]) -> None:
        nonlocal seen_wrapper
        if not seen_wrapper:
            seen_wrapper = True  # the <svg> wrapper added below
            return
        element = name.lower()
        if element not in _SVG_ALLOWED_ELEMENTS:
            raise ValueError(f"SVG element <{name}> is not allowed")
        for attribute, attribute_value in attributes.items():
            _check_svg_attribute(name, attribute, attribute_value)

    parser = expat.ParserCreate()
    parser.StartElementHandler = start_element
    parser.CommentHandler = _reject_svg_construct
    parser.StartCdataSectionHandler = _reject_svg_construct
    parser.ProcessingInstructionHandler = _reject_svg_construct
    parser.StartDoctypeDeclHandler = _reject_svg_construct
    try:
        parser.Parse(f"<svg>{cleaned}</svg>", True)
    except expat.ExpatError as error:
        reason = expat.ErrorString(error.code)
        raise ValueError(f"SVG markup is not well-formed: {reason}") from None
    return cleaned


class SymbolPort(BaseModel):
    id: str
    x: float
    y: float
    side: str = "left"

    @field_validator("id")
    @classmethod
    def _required_text(cls, value: str) -> str:
        return clean_required_text(value)

    @field_validator("side")
    @classmethod
    def _valid_side(cls, value: str) -> str:
        if value not in {"left", "right", "top", "bottom"}:
            raise ValueError("must be one of: left, right, top, bottom")
        return value


class PidSymbolCreate(BaseModel):
    name: str
    view_box: str = "0 0 64 40"
    svg: str
    ports: list[SymbolPort] = Field(default_factory=list)
    category: str | None = None
    legend: str | None = None
    tag_prefix: str | None = None

    @field_validator("category", "legend", "tag_prefix")
    @classmethod
    def _optional_meta(cls, value: str | None) -> str | None:
        return clean_optional_text(value)

    @field_validator("name", "view_box")
    @classmethod
    def _required_text(cls, value: str) -> str:
        return clean_required_text(value)

    @field_validator("svg")
    @classmethod
    def _safe_svg(cls, value: str) -> str:
        return clean_symbol_svg(value)


class PidSymbolUpdate(BaseModel):
    name: str | None = None
    view_box: str | None = None
    svg: str | None = None
    ports: list[SymbolPort] | None = None
    category: str | None = None
    legend: str | None = None
    tag_prefix: str | None = None

    @field_validator("name", "view_box")
    @classmethod
    def _required_text(cls, value: str | None) -> str | None:
        return clean_optional_text(value)

    @field_validator("svg")
    @classmethod
    def _safe_svg(cls, value: str | None) -> str | None:
        return None if value is None else clean_symbol_svg(value)


class PidSymbolRead(OrmModel):
    id: str
    name: str
    view_box: str
    svg: str
    ports: list[SymbolPort]
    category: str | None = None
    legend: str | None = None
    tag_prefix: str | None = None
    created_at: datetime
    updated_at: datetime


class LineClassCreate(BaseModel):
    name: str
    description: str | None = None
    material: str | None = None
    rating: str | None = None
    wall: str | None = None
    sizes: list[str] = Field(default_factory=list)
    insulation: str | None = None
    notes: str | None = None

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        return clean_required_text(value)

    @field_validator("sizes")
    @classmethod
    def _sizes(cls, value: list[str]) -> list[str]:
        cleaned = [str(entry).strip() for entry in value if str(entry).strip()]
        return list(dict.fromkeys(cleaned))


class LineClassUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    material: str | None = None
    rating: str | None = None
    wall: str | None = None
    sizes: list[str] | None = None
    insulation: str | None = None
    notes: str | None = None

    @field_validator("name")
    @classmethod
    def _name(cls, value: str | None) -> str | None:
        return clean_optional_text(value)


class LineClassRead(OrmModel):
    id: str
    project_id: str
    name: str
    description: str | None
    material: str | None
    rating: str | None
    wall: str | None
    sizes: list[str]
    insulation: str | None
    notes: str | None
    created_at: datetime
    updated_at: datetime


class LineClassImportIn(BaseModel):
    """CSV text with a header row.

    Columns: name, material, rating, wall, sizes (semicolon separated), insulation,
    description, notes.
    """

    csv: str
    replace: bool = False


class LineClassImportRead(BaseModel):
    created: int
    updated: int
    errors: list[str]


class TagSchemeIn(BaseModel):
    scheme: dict[str, Any]

    @field_validator("scheme")
    @classmethod
    def _validate_scheme(cls, value: dict[str, Any]) -> dict[str, Any]:
        kind = value.get("kind", "simple")
        if kind not in {"simple", "structured"}:
            raise ValueError("kind must be simple or structured")
        separator = value.get("separator", "-")
        if not isinstance(separator, str) or len(separator) > 2:
            raise ValueError("separator must be a string of at most two characters")
        for key in ("functionLetters", "firstLetters", "succeedingLetters", "systems", "classes"):
            entries = value.get(key, [])
            if not isinstance(entries, list) or any(
                not isinstance(entry, dict) for entry in entries
            ):
                raise ValueError(f"{key} must be a list of objects")
        length = value.get("sequenceLength", 1)
        if not isinstance(length, int) or length < 1 or length > 6:
            raise ValueError("sequenceLength must be between 1 and 6")
        return value


class TagSchemeRead(BaseModel):
    project_id: str
    scheme: dict[str, Any] | None


SCHEMATIC_SCHEMA_VERSION = 1


class SchematicDocumentIn(BaseModel):
    document: dict[str, Any]

    @field_validator("document")
    @classmethod
    def _validate_document(cls, value: dict[str, Any]) -> dict[str, Any]:
        if value.get("schemaVersion") != SCHEMATIC_SCHEMA_VERSION:
            raise ValueError(f"schemaVersion must be {SCHEMATIC_SCHEMA_VERSION}")
        if not isinstance(value.get("sheet"), dict):
            raise ValueError("sheet is required")
        items = value.get("items")
        if not isinstance(items, list):
            raise ValueError("items must be a list")
        seen: set[str] = set()
        for item in items:
            if not isinstance(item, dict) or not isinstance(item.get("id"), str) or not item["id"]:
                raise ValueError("every item needs a string id")
            if item["id"] in seen:
                raise ValueError(f"duplicate item id {item['id']}")
            seen.add(item["id"])
            if not isinstance(item.get("kind"), str):
                raise ValueError(f"item {item['id']} has no kind")
        return value


class SchematicRead(BaseModel):
    diagram_id: str
    revision: int
    document: dict[str, Any] | None


VALID_SHEET_SIZES = {"A4", "A3", "A2", "A1", "A0", "ANSI_A", "ANSI_B", "ANSI_C", "ANSI_D", "ANSI_E"}
VALID_FRAME_TEMPLATES = {"none", "basic", "fsdp-standard"}


def _clean_sheet_size(value: str | None) -> str | None:
    if value is None:
        return None
    if value not in VALID_SHEET_SIZES:
        raise ValueError(f"size must be one of {sorted(VALID_SHEET_SIZES)}")
    return value


def _clean_frame_template(value: str | None) -> str | None:
    if value is None:
        return None
    if value not in VALID_FRAME_TEMPLATES:
        raise ValueError(f"frame_template must be one of {sorted(VALID_FRAME_TEMPLATES)}")
    return value


# Fields stamped by the release workflow from the authenticated user; clients
# cannot write them (a non-null value is rejected rather than silently dropped).
_STAMPED_REVISION_FIELDS = ("checked_by", "checked_date", "approved_by", "approved_date")


def _reject_stamped(value: str | None) -> None:
    if value is not None and str(value).strip():
        raise ValueError(
            "is stamped by the release workflow (POST /drawings/{id}/submit and /release) "
            "and cannot be set directly"
        )
    return None


class DrawingRevisionCreate(BaseModel):
    label: str = "-"
    description: str = "Initial issue"
    drawn_by: str | None = None
    drawn_date: str | None = None
    checked_by: str | None = None
    checked_date: str | None = None
    approved_by: str | None = None
    approved_date: str | None = None

    @field_validator("label")
    @classmethod
    def _label(cls, value: str) -> str:
        return clean_required_text(value)

    @field_validator(*_STAMPED_REVISION_FIELDS)
    @classmethod
    def _stamped(cls, value: str | None) -> None:
        return _reject_stamped(value)


class DrawingRevisionUpdate(BaseModel):
    label: str | None = None
    description: str | None = None
    drawn_by: str | None = None
    drawn_date: str | None = None
    checked_by: str | None = None
    checked_date: str | None = None
    approved_by: str | None = None
    approved_date: str | None = None

    @field_validator(*_STAMPED_REVISION_FIELDS)
    @classmethod
    def _stamped(cls, value: str | None) -> None:
        return _reject_stamped(value)


DrawingStatus = Literal["draft", "in_review", "released"]
DRAWING_STATUSES: tuple[str, ...] = ("draft", "in_review", "released")


class DrawingRevisionRead(OrmModel):
    id: str
    drawing_id: str
    sequence: int
    label: str
    description: str
    status: DrawingStatus
    drawn_by: str | None
    drawn_date: str | None
    checked_by: str | None
    checked_date: str | None
    submitted_by: str | None = None
    submitted_at: datetime | None = None
    approved_by: str | None
    approved_date: str | None
    approved_at: datetime | None = None
    created_at: datetime


class DrawingReviseIn(BaseModel):
    """Optional label and description for the revision opened by POST /drawings/{id}/revise."""

    label: str | None = None
    description: str | None = None

    @field_validator("label", "description")
    @classmethod
    def _text(cls, value: str | None) -> str | None:
        return clean_optional_text(value)


class RevisionSnapshotRead(BaseModel):
    revision_id: str
    drawing_id: str
    label: str
    sequence: int
    status: DrawingStatus
    approved_by: str | None
    approved_at: datetime | None
    snapshot: dict[str, Any]


class DrawingSheetCreate(BaseModel):
    title: str | None = None
    source_diagram_id: str | None = None
    document: dict[str, Any] | None = None

    @field_validator("document")
    @classmethod
    def _document(cls, value: dict[str, Any] | None) -> dict[str, Any] | None:
        if value is None:
            return None
        return SchematicDocumentIn(document=value).document


class SheetIndexItemIn(BaseModel):
    """One symbol or equipment item as indexed by the engine at save time."""

    item_id: str
    kind: str
    category: str | None = None
    symbol_key: str | None = None
    symbol_name: str | None = None
    tag: str | None = None
    label: str | None = None
    zone: str | None = None
    x: float | None = None
    y: float | None = None
    part_id: str | None = None
    dnp: bool = False
    spare: int = 0
    fields: dict[str, Any] = Field(default_factory=dict)

    @field_validator("kind")
    @classmethod
    def _kind(cls, value: str) -> str:
        if value not in {"symbol", "equipment"}:
            raise ValueError("must be 'symbol' or 'equipment'")
        return value

    @field_validator("spare")
    @classmethod
    def _spare(cls, value: int) -> int:
        return max(0, value)


class SheetIndexLineIn(BaseModel):
    line_id: str
    line_number: str | None = None
    line_type: str = "process"
    service: str | None = None
    size: str | None = None
    spec: str | None = None
    line_class: str | None = None
    from_item: str | None = None
    from_tag: str | None = None
    to_item: str | None = None
    to_tag: str | None = None
    zone: str | None = None
    length_mm: float = 0.0
    length_m: float | None = None
    connection_count: int = 0
    tee_count: int = 0
    design_pressure: str | None = None
    design_temperature: str | None = None
    operating_pressure: str | None = None
    operating_temperature: str | None = None
    insulation: str | None = None
    tracing: str | None = None
    fields: dict[str, Any] = Field(default_factory=dict)


class SheetIndexIn(BaseModel):
    items: list[SheetIndexItemIn] = Field(default_factory=list)
    lines: list[SheetIndexLineIn] = Field(default_factory=list)


class SheetItemRead(SheetIndexItemIn, OrmModel):
    id: str
    sheet_id: str


class SheetLineRead(SheetIndexLineIn, OrmModel):
    id: str
    sheet_id: str


class SheetIndexRead(BaseModel):
    sheet_id: str
    items: list[SheetItemRead]
    lines: list[SheetLineRead]


class ProjectSheetItemRead(BaseModel):
    """A tagged item of a project's drawings: a trace-link target ("sheet_item")."""

    id: str
    sheet_id: str
    item_id: str
    kind: str
    category: str | None
    tag: str
    label: str | None
    symbol_name: str | None
    zone: str | None
    part_id: str | None
    drawing_id: str
    drawing_number: str
    drawing_title: str
    sheet_no: int


class StaleSheetRead(BaseModel):
    """A sheet whose stored index/DRC does not reflect its document or dependencies."""

    sheet_id: str
    sheet_no: int
    drawing_id: str
    drawing_number: str


class EngineStatusRead(BaseModel):
    """Whether the server can index and check sheets itself (FSDP_ENGINE_CLI)."""

    enabled: bool
    # Enabled and the bundle exists at the configured path.
    available: bool


class ReindexErrorRead(StaleSheetRead):
    message: str


class ReindexRead(BaseModel):
    """Result of a server-side re-index run."""

    # Drawings that had stale sheets, and how many sheets were stale when the run started.
    drawings: int
    stale: int
    indexed: int
    # Left alone: saved, re-flagged, or changed while the engine ran.
    skipped: int
    failed: int
    errors: list[ReindexErrorRead] = []
    # Sheets of those drawings that are still stale after the run.
    stale_sheets: list[StaleSheetRead] = []


class ListColumnRead(BaseModel):
    key: str
    label: str


class ListRead(BaseModel):
    """An engineering list (instrument index, line list, ...) with its header."""

    kind: str
    title: str
    scope: str
    header: dict[str, Any]
    columns: list[ListColumnRead]
    rows: list[dict[str, Any]]
    # Sheets whose index rows may not match their documents (re-save to refresh).
    stale_sheets: list[StaleSheetRead] = []


DRC_SEVERITIES = {"error", "warning", "info"}


class DrcFindingIn(BaseModel):
    key: str
    rule: str
    severity: str = "warning"
    message: str
    item_id: str | None = Field(default=None, validation_alias=AliasChoices("item_id", "itemId"))
    subject: str | None = None
    zone: str | None = None
    requirement_id: str | None = Field(
        default=None, validation_alias=AliasChoices("requirement_id", "requirementId")
    )

    @field_validator("severity")
    @classmethod
    def _severity(cls, value: str) -> str:
        if value not in DRC_SEVERITIES:
            raise ValueError("must be one of: " + ", ".join(sorted(DRC_SEVERITIES)))
        return value


class DrcRequirementCheckIn(BaseModel):
    requirement_id: str = Field(validation_alias=AliasChoices("requirement_id", "requirementId"))
    item_id: str = Field(validation_alias=AliasChoices("item_id", "itemId"))
    subject: str | None = None
    zone: str | None = None
    status: str = "pass"
    message: str = ""

    @field_validator("status")
    @classmethod
    def _status(cls, value: str) -> str:
        if value not in {"pass", "fail"}:
            raise ValueError("must be 'pass' or 'fail'")
        return value


class DrcIn(BaseModel):
    """The engine's DRC run for a sheet: open findings and requirement checks."""

    findings: list[DrcFindingIn] = Field(default_factory=list)
    checks: list[DrcRequirementCheckIn] = Field(default_factory=list)


class DrcResultRead(OrmModel):
    id: str
    sheet_id: str
    key: str
    rule: str
    severity: str
    message: str
    item_id: str | None
    subject: str | None
    zone: str | None
    requirement_id: str | None


class DrcWaiverIn(BaseModel):
    key: str
    reason: str

    @field_validator("key", "reason")
    @classmethod
    def _text(cls, value: str) -> str:
        return clean_required_text(value)


class DrcWaiverRead(OrmModel):
    id: str
    sheet_id: str
    key: str
    reason: str
    waived_by: str | None
    created_at: datetime


class DrcRequirementCheckRead(OrmModel):
    id: str
    sheet_id: str
    requirement_id: str
    item_id: str
    subject: str | None
    zone: str | None
    status: str
    message: str


class SheetDrcRead(BaseModel):
    sheet_id: str
    sheet_no: int
    index_stale: bool = False
    counts: dict[str, int]
    findings: list[DrcResultRead]
    waivers: list[DrcWaiverRead]
    checks: list[DrcRequirementCheckRead]


class DrawingDrcRead(BaseModel):
    drawing_id: str
    counts: dict[str, int]
    sheets: list[SheetDrcRead]


class VerificationRowRead(BaseModel):
    requirement_id: str
    key: str
    title: str
    status: str
    constraint: dict[str, Any] | None
    checked: int
    passed: int
    failed: int
    verdict: str
    drawings: list[dict[str, Any]]
    linked_components: int
    linked_drawings: int
    failures: list[DrcRequirementCheckRead]


class VerificationMatrixRead(BaseModel):
    project_id: str
    rows: list[VerificationRowRead]
    # Sheets whose checks are out of date: re-save them before trusting the verdicts.
    stale_sheets: list[StaleSheetRead] = []


class DrawingSheetUpdate(BaseModel):
    title: str | None = None
    document: dict[str, Any] | None = None
    # Index rows computed by the engine for this document (replaces the stored index).
    index: SheetIndexIn | None = None
    # The engine's DRC run for this document (replaces stored findings and checks).
    drc: DrcIn | None = None

    @field_validator("document")
    @classmethod
    def _document(cls, value: dict[str, Any] | None) -> dict[str, Any] | None:
        if value is None:
            return None
        return SchematicDocumentIn(document=value).document


class DrawingSheetRead(OrmModel):
    id: str
    drawing_id: str
    sheet_no: int
    title: str | None
    source_diagram_id: str | None
    document: dict[str, Any]
    index_stale: bool
    indexed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class DrawingSheetSummary(OrmModel):
    id: str
    sheet_no: int
    title: str | None
    source_diagram_id: str | None
    index_stale: bool
    indexed_at: datetime | None


class DrawingCreate(BaseModel):
    title: str
    number: str | None = None
    system_id: str | None = None
    size: str = "A3"
    units: str = "mm"
    discipline: str = "P&ID"
    frame_template: str = "fsdp-standard"
    fields: dict[str, Any] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)
    first_sheet: DrawingSheetCreate | None = None
    revision: DrawingRevisionCreate | None = None

    @field_validator("title")
    @classmethod
    def _title(cls, value: str) -> str:
        return clean_required_text(value)

    @field_validator("number")
    @classmethod
    def _number(cls, value: str | None) -> str | None:
        return clean_optional_text(value)

    @field_validator("size")
    @classmethod
    def _size(cls, value: str) -> str:
        return _clean_sheet_size(value) or "A3"

    @field_validator("frame_template")
    @classmethod
    def _frame(cls, value: str) -> str:
        return _clean_frame_template(value) or "fsdp-standard"


class DrawingUpdate(BaseModel):
    title: str | None = None
    number: str | None = None
    system_id: str | None = None
    size: str | None = None
    units: str | None = None
    discipline: str | None = None
    # Accepted only when equal to the current status; transitions go through the
    # submit / release / withdraw / revise actions.
    status: DrawingStatus | None = None
    frame_template: str | None = None
    fields: dict[str, Any] | None = None
    notes: list[str] | None = None

    @field_validator("title", "number")
    @classmethod
    def _text(cls, value: str | None) -> str | None:
        return clean_optional_text(value)

    @field_validator("size")
    @classmethod
    def _size(cls, value: str | None) -> str | None:
        return _clean_sheet_size(value)

    @field_validator("frame_template")
    @classmethod
    def _frame(cls, value: str | None) -> str | None:
        return _clean_frame_template(value)


class DrawingRead(OrmModel):
    id: str
    project_id: str
    system_id: str | None
    number: str
    title: str
    size: str
    units: str
    discipline: str
    status: DrawingStatus
    frame_template: str
    fields: dict[str, Any]
    notes: list[str]
    sheets: list[DrawingSheetSummary]
    revisions: list[DrawingRevisionRead]
    current_revision: DrawingRevisionRead | None = None
    copied_from_id: str | None = None
    copied_from_number: str | None = None
    copied_from_revision: str | None = None
    created_at: datetime
    updated_at: datetime


class SheetExportIn(BaseModel):
    """Rendered SVG of one sheet (from the shared renderer) to convert on the server."""

    svg: str
    format: str = "pdf"
    dpi: int = 300
    # Extra SVG pages appended after the sheet (PDF only), e.g. the DRC findings page.
    pages: list[str] = Field(default_factory=list)

    @field_validator("svg")
    @classmethod
    def _svg(cls, value: str) -> str:
        return cls._check_svg(value)

    @field_validator("pages")
    @classmethod
    def _pages(cls, value: list[str]) -> list[str]:
        if len(value) > 10:
            raise ValueError("at most 10 extra pages")
        return [cls._check_svg(page) for page in value]

    @staticmethod
    def _check_svg(value: str) -> str:
        text = value.strip()
        if not text.startswith("<?xml") and not text.startswith("<svg"):
            raise ValueError("svg must be an SVG document")
        if len(text) > 20_000_000:
            raise ValueError("svg is too large")
        return text

    @field_validator("format")
    @classmethod
    def _format(cls, value: str) -> str:
        if value not in {"pdf", "png", "svg"}:
            raise ValueError("format must be pdf, png, or svg")
        return value

    @field_validator("dpi")
    @classmethod
    def _dpi(cls, value: int) -> int:
        if value < 50 or value > 1200:
            raise ValueError("dpi must be between 50 and 1200")
        return value


class DiagramSummaryRead(OrmModel):
    """A legacy diagram without its graph, for listings."""

    id: str
    system_id: str
    name: str
    diagram_type: str
    revision: int
    created_at: datetime
    updated_at: datetime


class DiagramRead(DiagramSummaryRead):
    graph: dict[str, Any]


class ComponentInstanceRead(OrmModel):
    """A part placed on a legacy diagram (read-only history)."""

    id: str
    diagram_id: str
    node_id: str | None = None
    node_external_id: str | None = None
    part_id: str | None = None
    tag: str
    quantity: int
    properties: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime
    updated_at: datetime


CONSTRAINT_KINDS = {
    "material_in",
    "material_not_in",
    "pressure_rating_min",
    "part_qualified",
    "line_class_in",
    "relief_required",
}


def clean_constraint(value: dict[str, Any] | None) -> dict[str, Any] | None:
    """Normalize a requirement constraint: kind, string values, optional scope lists."""
    if value is None:
        return None
    kind = value.get("kind")
    if kind not in CONSTRAINT_KINDS:
        raise ValueError("constraint.kind must be one of: " + ", ".join(sorted(CONSTRAINT_KINDS)))
    raw_values = value.get("values") or []
    if not isinstance(raw_values, list):
        raise ValueError("constraint.values must be a list")
    values = [str(entry).strip() for entry in raw_values if str(entry).strip()]
    if kind not in {"relief_required", "part_qualified"} and not values:
        raise ValueError(f"constraint.values must not be empty for {kind}")
    scope_in = value.get("scope") or {}
    scope: dict[str, list[str]] = {}
    for field in ("categories", "services"):
        entries = scope_in.get(field) if isinstance(scope_in, dict) else None
        if entries:
            scope[field] = [str(entry).strip() for entry in entries if str(entry).strip()]
    return {"kind": kind, "values": values, "scope": scope}


class RequirementCreate(BaseModel):
    project_id: str
    key: str
    title: str
    text: str
    requirement_type: str
    verification_method: str | None = None
    status: str = "draft"
    owner: str | None = None
    constraint: dict[str, Any] | None = None

    @field_validator("key", "title", "text", "requirement_type")
    @classmethod
    def _required_text(cls, value: str) -> str:
        return clean_required_text(value)

    @field_validator("constraint")
    @classmethod
    def _constraint(cls, value: dict[str, Any] | None) -> dict[str, Any] | None:
        return clean_constraint(value)


class RequirementUpdate(BaseModel):
    key: str | None = None
    title: str | None = None
    text: str | None = None
    requirement_type: str | None = None
    verification_method: str | None = None
    status: str | None = None
    owner: str | None = None
    constraint: dict[str, Any] | None = None

    @field_validator("key", "title", "text", "requirement_type")
    @classmethod
    def _required_text(cls, value: str | None) -> str | None:
        return clean_optional_text(value)

    @field_validator("constraint")
    @classmethod
    def _constraint(cls, value: dict[str, Any] | None) -> dict[str, Any] | None:
        return clean_constraint(value)


class RequirementRead(RequirementCreate, OrmModel):
    id: str
    created_at: datetime
    updated_at: datetime


class TraceLinkCreate(BaseModel):
    source_type: str
    source_id: str
    target_type: str
    target_id: str
    link_type: str
    rationale: str | None = None


class TraceLinkRead(TraceLinkCreate, OrmModel):
    id: str
    created_at: datetime
    updated_at: datetime


class BomSnapshotRead(OrmModel):
    id: str
    diagram_id: str | None
    drawing_id: str | None = None
    source_kind: str = "diagram"
    revision: int
    status: str
    rows: list[dict[str, Any]]
    drawing_revision: str | None = None
    stale_sheets: list[dict[str, Any]] = []
    released_by: str | None = None
    released_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    @field_validator("stale_sheets", mode="before")
    @classmethod
    def _stale(cls, value: list | None) -> list:
        return value or []


class ProjectBomRead(BomSnapshotRead):
    diagram_name: str


VALID_BOM_STATUSES = {"draft", "released"}


class BomStatusUpdate(BaseModel):
    status: str

    @field_validator("status")
    @classmethod
    def _status(cls, value: str) -> str:
        if value not in VALID_BOM_STATUSES:
            raise ValueError("must be one of: " + ", ".join(sorted(VALID_BOM_STATUSES)))
        return value


class BomReadinessIssue(BaseModel):
    part_number: str | None
    component_tags: list[str]
    warnings: list[str]
    # Issue code and severity ("blocking" stops release, "warning" informs).
    code: str = "part_incomplete"
    severity: str = "warning"


class BomReadinessRead(BaseModel):
    snapshot_id: str
    row_count: int
    issue_count: int
    blocking_count: int = 0
    warning_count: int = 0
    ready: bool
    issues: list[BomReadinessIssue]


class BomQuantityChange(BaseModel):
    part_number: str | None
    description: str | None
    # Tube rows store length in meters (often fractional); piece parts stay whole counts.
    from_quantity: float
    to_quantity: float


class BomDiffRead(BaseModel):
    snapshot_id: str
    against_id: str
    added: list[dict[str, Any]]
    removed: list[dict[str, Any]]
    changed: list[BomQuantityChange]


class ImpactSheetItemRead(BaseModel):
    """A tagged item on a drawing sheet touched by the change."""

    id: str
    sheet_id: str
    item_id: str
    tag: str | None
    zone: str | None
    part_id: str | None
    drawing_id: str
    drawing_number: str
    sheet_no: int


class ImpactDrawingRead(BaseModel):
    id: str
    project_id: str
    number: str
    title: str
    status: str
    revision: str | None
    sheets: list[int]


class ImpactRequirementRead(BaseModel):
    id: str
    project_id: str
    key: str
    title: str
    status: str | None


class ImpactPartRead(BaseModel):
    id: str
    part_number: str
    description: str


class ImpactRead(BaseModel):
    object_type: str
    object_id: str
    direct_links: list[TraceLinkRead]
    affected_bom_snapshots: list[BomSnapshotRead]
    affected_components: list[ComponentInstanceRead]
    affected_drawings: list[ImpactDrawingRead] = []
    affected_sheet_items: list[ImpactSheetItemRead] = []
    affected_requirements: list[ImpactRequirementRead] = []
    affected_parts: list[ImpactPartRead] = []


class ApiTokenCreate(BaseModel):
    name: str
    expires_in_days: int | None = Field(default=None, ge=1, le=3650)

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        return clean_required_text(value)[:120]


class ApiTokenRead(OrmModel):
    id: str
    name: str
    prefix: str
    expires_at: datetime | None
    last_used_at: datetime | None
    created_at: datetime


class ApiTokenCreated(ApiTokenRead):
    # The secret itself: returned once at creation and never stored.
    token: str


class SearchHit(BaseModel):
    """One search result with everything the client needs to open it."""

    kind: Literal["tag", "line", "drawing", "part", "requirement", "system", "project"]
    id: str
    title: str
    subtitle: str = ""
    status: str | None = None
    project_id: str | None = None
    project_name: str | None = None
    system_id: str | None = None
    drawing_id: str | None = None
    sheet_id: str | None = None
    # Document item id on the sheet (what Drafting centres on).
    item_id: str | None = None


class SearchRead(BaseModel):
    query: str
    hits: list[SearchHit]


class DrawingCopyIn(BaseModel):
    # Defaults: same project, next free number, "<title> (copy)".
    project_id: str | None = None
    system_id: str | None = None
    number: str | None = None
    title: str | None = None

    @field_validator("number", "title")
    @classmethod
    def _text(cls, value: str | None) -> str | None:
        return clean_optional_text(value)


MemberRole = Literal["viewer", "engineer", "owner"]


class ProjectMemberRead(BaseModel):
    user_id: str
    email: str
    name: str
    role: MemberRole
    # The account's own role; a viewer account stays read-only whatever its membership.
    account_role: str
    is_active: bool


class ProjectAccessRead(BaseModel):
    project_id: str
    restricted: bool
    members: list[ProjectMemberRead]
    # Whether the caller may change the restriction and the member list.
    can_manage: bool
    # The caller's own access.
    can_write: bool


class ProjectAccessUpdate(BaseModel):
    restricted: bool


class ProjectMemberIn(BaseModel):
    role: MemberRole


class UserDirectoryEntry(OrmModel):
    id: str
    email: str
    name: str
    role: str


class AuthConfigRead(BaseModel):
    sso_enabled: bool
    sso_label: str
    password_login_enabled: bool


class LineageDrawingRead(BaseModel):
    id: str
    number: str
    title: str
    status: str
    revision: str | None
    project_id: str
    project_name: str
    created_at: datetime


class LineageRead(BaseModel):
    drawing_id: str
    # The drawing this one was copied from; null when it is not a copy, or when the
    # source was deleted or is in a project the caller may not see (the number and
    # revision at the time of the copy remain in copied_from_*).
    source: LineageDrawingRead | None
    copied_from_number: str | None
    copied_from_revision: str | None
    # Whether the source has been released again or revised since the copy was taken.
    source_revision_changed: bool = False
    copies: list[LineageDrawingRead]


class LineageFieldChange(BaseModel):
    field: str
    source: str | None
    copy_value: str | None = Field(serialization_alias="copy")


class LineageRowDiff(BaseModel):
    kind: Literal["item", "line"]
    change: Literal["added", "removed", "changed"]
    sheet_no: int
    # Document id of the item or line; the same on both sides, as a copy keeps ids.
    item_id: str
    # Tag or line number: the copy's for added and changed rows, the source's for removed.
    label: str
    description: str = ""
    changes: list[LineageFieldChange] = Field(default_factory=list)


class LineageDiffRead(BaseModel):
    drawing_id: str
    source_id: str
    source_number: str
    counts: dict[str, int]
    rows: list[LineageRowDiff]
    # Sheets present on one side only (sheet numbers).
    sheets_added: list[int]
    sheets_removed: list[int]
    # Sheets whose index is out of date, so their rows may be incomplete.
    stale: list[str]

# ---- Hazards (safety register) ----

HazardCategory = Literal[
    "overpressure",
    "backflow",
    "ignition",
    "contamination",
    "single_point_failure",
    "trapped_fluid",
    "other",
]
HazardStatus = Literal["open", "mitigated", "accepted", "closed"]


class HazardCreate(BaseModel):
    # Omit the key to get the next free HAZ-nnn of the project.
    key: str | None = Field(default=None, max_length=80)
    title: str = Field(max_length=200)
    description: str | None = None
    category: HazardCategory = "other"
    severity: int = Field(default=1, ge=1, le=4)
    likelihood: int = Field(default=1, ge=1, le=5)
    mitigation: str | None = None
    status: HazardStatus = "open"
    owner: str | None = Field(default=None, max_length=160)

    @field_validator("title")
    @classmethod
    def _title(cls, value: str) -> str:
        return clean_required_text(value)

    @field_validator("key")
    @classmethod
    def _key(cls, value: str | None) -> str | None:
        return None if value is None or not value.strip() else value.strip()


class HazardUpdate(BaseModel):
    key: str | None = Field(default=None, max_length=80)
    title: str | None = Field(default=None, max_length=200)
    description: str | None = None
    category: HazardCategory | None = None
    severity: int | None = Field(default=None, ge=1, le=4)
    likelihood: int | None = Field(default=None, ge=1, le=5)
    mitigation: str | None = None
    status: HazardStatus | None = None
    owner: str | None = Field(default=None, max_length=160)

    @field_validator("key", "title")
    @classmethod
    def _required_text(cls, value: str | None) -> str | None:
        return clean_optional_text(value)


class HazardRead(OrmModel):
    id: str
    project_id: str
    key: str
    title: str
    description: str | None
    category: str
    severity: int
    likelihood: int
    # Derived: severity x likelihood, and its level (low, medium, high).
    risk_score: int
    risk_level: str
    mitigation: str | None
    status: str
    owner: str | None
    # Trace links with this hazard as source (drawing items, requirements, ...).
    links: list[TraceLinkRead] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


# ---- Analyses (stored calculations) ----

AnalysisKind = Literal["pressure_drop", "relief_sizing"]
AnalysisStatus = Literal["draft", "checked", "approved", "superseded"]


class CvItemIn(BaseModel):
    name: str = Field(default="", max_length=120)
    # US flow coefficient: US gal/min of 60 degF water at 1 psi pressure drop.
    cv: float = Field(gt=0, allow_inf_nan=False)


class PressureDropSegmentIn(BaseModel):
    name: str = Field(default="", max_length=120)
    inner_diameter_mm: float = Field(gt=0, allow_inf_nan=False)
    length_m: float = Field(default=0, ge=0, allow_inf_nan=False)
    # Absolute roughness.
    roughness_mm: float = Field(default=0, ge=0, allow_inf_nan=False)
    # Sum of minor-loss K factors referred to this segment's velocity head.
    k_sum: float = Field(default=0, ge=0, allow_inf_nan=False)
    # Outlet height minus inlet height; positive when the line rises.
    elevation_change_m: float = Field(default=0, allow_inf_nan=False)
    cv_items: list[CvItemIn] = Field(default_factory=list, max_length=50)


class PressureDropInputs(BaseModel):
    """Inputs of `app.services.analysis.pressure_drop` (units are in the field names)."""

    model_config = ConfigDict(extra="forbid")

    fluid_name: str = Field(default="", max_length=120)
    density_kg_m3: float = Field(gt=0, allow_inf_nan=False)
    # Dynamic viscosity; 1 mPa.s = 1 cP.
    viscosity_mpa_s: float = Field(gt=0, allow_inf_nan=False)
    mass_flow_kg_s: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    volumetric_flow_l_min: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    velocity_limit_m_s: float = Field(default=3.0, gt=0, allow_inf_nan=False)
    segments: list[PressureDropSegmentIn] = Field(min_length=1, max_length=200)

    @model_validator(mode="after")
    def _one_flow(self) -> "PressureDropInputs":
        if (self.mass_flow_kg_s is None) == (self.volumetric_flow_l_min is None):
            raise ValueError("give either mass_flow_kg_s or volumetric_flow_l_min, not both")
        return self


class ReliefSizingInputs(BaseModel):
    """Inputs of `app.services.analysis.relief_sizing` (units are in the field names)."""

    model_config = ConfigDict(extra="forbid")

    service: Literal["gas", "liquid"]
    fluid_name: str = Field(default="", max_length=120)
    set_pressure_kpag: float = Field(gt=0, allow_inf_nan=False)
    overpressure_pct: float = Field(default=10, ge=0, le=100, allow_inf_nan=False)
    # Total back pressure at the valve outlet while relieving.
    back_pressure_kpag: float = Field(default=0, ge=0, allow_inf_nan=False)
    atmospheric_pressure_kpa: float = Field(default=101.325, gt=0, le=200, allow_inf_nan=False)
    # None: API 520 preliminary value (0.975 gas, 0.65 liquid).
    kd: float | None = Field(default=None, gt=0, le=1, allow_inf_nan=False)
    kc: float = Field(default=1.0, gt=0, le=1, allow_inf_nan=False)
    # Gas or vapour.
    mass_rate_kg_h: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    relieving_temperature_c: float | None = Field(default=None, gt=-273.15, allow_inf_nan=False)
    molar_mass_kg_kmol: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    k: float | None = Field(default=None, gt=1, le=3, allow_inf_nan=False)
    z: float = Field(default=1.0, gt=0, le=3, allow_inf_nan=False)
    kb: float = Field(default=1.0, gt=0, le=1, allow_inf_nan=False)
    # Liquid.
    volume_rate_l_min: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    density_kg_m3: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    viscosity_mpa_s: float | None = Field(default=None, gt=0, allow_inf_nan=False)
    kw: float = Field(default=1.0, gt=0, le=1, allow_inf_nan=False)

    @model_validator(mode="after")
    def _service_fields(self) -> "ReliefSizingInputs":
        required = (
            ("mass_rate_kg_h", "relieving_temperature_c", "molar_mass_kg_kmol", "k")
            if self.service == "gas"
            else ("volume_rate_l_min", "density_kg_m3")
        )
        missing = [name for name in required if getattr(self, name) is None]
        if missing:
            raise ValueError(f"{self.service} service needs: {', '.join(missing)}")
        return self


ANALYSIS_INPUT_MODELS: dict[str, type[BaseModel]] = {
    "pressure_drop": PressureDropInputs,
    "relief_sizing": ReliefSizingInputs,
}


class AnalysisPreviewIn(BaseModel):
    kind: AnalysisKind
    inputs: dict[str, Any]


class AnalysisPreviewRead(BaseModel):
    kind: str
    # Inputs as validated and normalized (defaults filled in).
    inputs: dict[str, Any]
    results: dict[str, Any]


class AnalysisCreate(AnalysisPreviewIn):
    name: str = Field(max_length=200)
    drawing_id: str | None = None
    status: AnalysisStatus = "draft"

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        return clean_required_text(value)


class AnalysisUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=200)
    drawing_id: str | None = None
    status: AnalysisStatus | None = None
    # When given, the results are recomputed from these inputs.
    inputs: dict[str, Any] | None = None

    @field_validator("name")
    @classmethod
    def _name(cls, value: str | None) -> str | None:
        return clean_optional_text(value)


class AnalysisRead(OrmModel):
    id: str
    project_id: str
    drawing_id: str | None
    kind: str
    name: str
    inputs: dict[str, Any]
    results: dict[str, Any]
    status: str
    created_by: str | None
    created_at: datetime
    updated_at: datetime
