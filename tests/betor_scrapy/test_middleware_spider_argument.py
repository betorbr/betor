from typing import Any, Dict, Iterator, Tuple

import pytest
from scrapy.utils.deprecate import argument_is_required
from scrapy.utils.misc import load_object

import betor_scrapy.middlewares
import betor_scrapy.settings

COMPONENT_HOOKS: Dict[str, Tuple[str, ...]] = {
    "DOWNLOADER_MIDDLEWARES": (
        "process_request",
        "process_response",
        "process_exception",
    ),
    "SPIDER_MIDDLEWARES": (
        "process_spider_input",
        "process_spider_output",
        "process_spider_exception",
    ),
    "ITEM_PIPELINES": ("open_spider", "close_spider", "process_item"),
}


def iter_component_hooks(
    components: Dict[str, Any], hooks: Tuple[str, ...]
) -> Iterator[Tuple[str, str, Any]]:
    for component_path, cls in components.items():
        for hook in hooks:
            method = getattr(cls, hook, None)
            if method is not None:
                yield component_path, hook, method


def find_required_spider_hooks(
    components: Dict[str, Any], hooks: Tuple[str, ...]
) -> list[str]:
    return [
        f"{component_path}.{hook}"
        for component_path, hook, method in iter_component_hooks(components, hooks)
        if argument_is_required(method, "spider")
    ]


@pytest.mark.parametrize("settings_name,hooks", COMPONENT_HOOKS.items())
def test_registered_components_do_not_require_spider(
    settings_name: str, hooks: Tuple[str, ...]
) -> None:
    settings_value = getattr(betor_scrapy.settings, settings_name, None) or {}
    components = {
        component_path: load_object(component_path) for component_path in settings_value
    }

    assert find_required_spider_hooks(components, hooks) == []


def test_exported_middlewares_do_not_require_spider() -> None:
    components = {
        name: getattr(betor_scrapy.middlewares, name)
        for name in betor_scrapy.middlewares.__all__
    }

    assert find_required_spider_hooks(components, ("process_request",)) == []
    assert find_required_spider_hooks(components, ("process_response",)) == []
    assert find_required_spider_hooks(components, ("process_exception",)) == []
    assert find_required_spider_hooks(components, ("process_spider_input",)) == []
    assert find_required_spider_hooks(components, ("process_spider_output",)) == []
    assert find_required_spider_hooks(components, ("process_spider_exception",)) == []
