"""MethodTrace in a Python program or a notebook:

    import methodtrace

    paper = methodtrace.parse_paper("paper.pdf")     # a dict, as the JSON of `methodtrace parse`
    text = methodtrace.markdown(paper)

docs/parsed_papers.md describes the dict. The functions ppi_... correct the error of
a tool in a rate or a mean (docs/statistics.md; `methodtrace map` does it for whole tables).
A file that cannot be used raises MethodTraceError or the error of the reader.

These names stay; the modules inside may change from version to version.
Each is imported when it is first used, so that a command loads only what
it needs.
"""
from importlib import import_module

_FROM = {"parse_paper": "parse", "markdown": "parse", "ppi_mean": "ppi", "ppi_stratified": "ppi",
         "ppi_difference": "ppi", "ppi_cluster": "ppi", "ppi_among": "ppi", "ppi_pair": "ppi",
         "ppi_number": "ppi", "ppi_number_difference": "ppi",
         "MethodTraceError": "errors", "__version__": "version"}
__all__ = sorted(_FROM)


def __getattr__(name):
    if name not in _FROM:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = globals()[name] = getattr(import_module(f".{_FROM[name]}", __name__), name)
    return value


def __dir__():
    return sorted({*globals(), *__all__})
