import bleach
import markdown as md
from slugify import slugify


ALLOWED_TAGS = [
    "p",
    "br",
    "strong",
    "em",
    "a",
    "ul",
    "ol",
    "li",
    "blockquote",
    "code",
    "pre",
    "img",
    "video",
    "source",
    "h1",
    "h2",
    "h3",
    "h4",
    "hr",
]
ALLOWED_ATTRIBUTES = {
    "a": ["href", "title", "target", "rel"],
    "img": ["src", "alt", "title", "loading", "width", "height"],
    "video": ["src", "controls", "poster", "width", "height", "preload"],
    "source": ["src", "type"],
}
ALLOWED_PROTOCOLS = ["http", "https", "mailto", "data"]

SUPPORTED_CONTENT_FORMATS = {"markdown", "html", "richtext"}


def sanitize_html(content: str) -> str:
    cleaned = bleach.clean(
        content,
        tags=ALLOWED_TAGS,
        attributes=ALLOWED_ATTRIBUTES,
        protocols=ALLOWED_PROTOCOLS,
        strip=True,
    )
    linked = bleach.linkify(cleaned, skip_tags={"pre", "code"})
    return linked


def generate_slug(title: str) -> str:
    return slugify(title, max_length=180)


def markdown_to_html(text: str) -> str:
    return md.markdown(
        text,
        extensions=[
            "extra",
            "fenced_code",
            "tables",
            "toc",
            "sane_lists",
            "nl2br",
        ],
        output_format="html5",
    )


def render_content(body_raw: str, content_format: str) -> str:
    fmt = (content_format or "").lower().strip()
    if fmt not in SUPPORTED_CONTENT_FORMATS:
        fmt = "markdown"

    if fmt == "markdown":
        rendered = markdown_to_html(body_raw)
    elif fmt == "html":
        rendered = body_raw
    else:
        # richtext payload is stored as HTML for v1.
        rendered = body_raw

    return sanitize_html(rendered)
