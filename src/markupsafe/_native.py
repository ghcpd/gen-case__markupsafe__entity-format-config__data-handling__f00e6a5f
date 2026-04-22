# Entity tables for HTML and XML escape modes.  HTML uses numeric character
# references for quotes (&#34;, &#39;); XML uses the named forms (&quot;,
# &apos;) which are also valid in HTML5.
_HTML_ESCAPE_TABLE: dict[str, str] = {
    "&": "&amp;",
    ">": "&gt;",
    "<": "&lt;",
    "'": "&#39;",
    '"': "&#34;",
}

_XML_ESCAPE_TABLE: dict[str, str] = {
    "&": "&amp;",
    ">": "&gt;",
    "<": "&lt;",
    "'": "&apos;",
    '"': "&quot;",
}


def _escape_inner(s: str, /) -> str:
    """Escape ``&``, ``<``, ``>``, ``'``, and ``"`` using HTML numeric
    character references for quotes."""
    return (
        s.replace("&", "&amp;")
        .replace(">", "&gt;")
        .replace("<", "&lt;")
        .replace("'", "&#39;")
        .replace('"', "&#34;")
    )


def _escape_inner_xml(s: str, /) -> str:
    """Escape ``&``, ``<``, ``>``, ``'``, and ``"`` using XML named
    entities for quotes (``&apos;`` and ``&quot;``)."""
    return (
        s.replace("&", "&amp;")
        .replace(">", "&gt;")
        .replace("<", "&lt;")
        .replace("'", "&apos;")
        .replace('"', "&quot;")
    )
