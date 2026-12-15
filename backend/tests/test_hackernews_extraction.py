"""Real DOM regression for adjacent story rows and stable discussion identity."""
import asyncio
import json
from pathlib import Path

from playwright.async_api import async_playwright
from app.engine.actions.base import ActionExecutionContext
from app.engine.actions.data_actions import handle_extract
from app.schemas.action import ActionParameters
from app.schemas.workflow import WorkflowDefinition


def test_adjacent_story_metadata_stays_paired_and_volatile_changes_are_ignored():
    async def run():
        async with async_playwright() as pw:
            browser = await pw.chromium.launch(headless=True)
            try:
                page = await browser.new_page()
                await page.route("https://news.ycombinator.com/**", lambda route: route.fulfill(body="<main></main>"))
                await page.goto("https://news.ycombinator.com/newest")
                params = ActionParameters(output_key="stories", collection_selector="tr.athing[id]", identity_field="story_url",
                    fields={"story_title": ".titleline > a", "article_url": ".titleline > a",
                        "story_url": "xpath=following-sibling::tr[1]//span[@class='age']/a[@href=concat('item?id=',ancestor::tr/preceding-sibling::tr[1]/@id)]"},
                    field_specs={"story_title": {"type": "text"}, "article_url": {"type": "url"}, "story_url": {"type": "url"}})
                data = json.loads((Path(__file__).resolve().parents[2] / "shared/examples/product_catalog_search.workflow.json").read_text())
                data["permissions"]["allowed_origins"] = ["https://news.ycombinator.com"]
                data["permissions"]["approved_extraction_selectors"] = [params.collection_selector]
                data["outputs"] = [{"id": "stories", "name": "Stories", "type": "array", "source_step_id": "extract"}]
                data["steps"] = [{"id": "extract", "type": "extract", "name": "Extract stories", "intent": "Read stories", "parameters": params.model_dump()}]
                wf = WorkflowDefinition.model_validate(data)
                html = "<table><tbody>" + "".join(
                    f'<tr class="athing submission" id="{story_id}"><td><span class="titleline"><a href="https://example.com/shared">Story {story_id}</a></span></td></tr>'
                    f'<tr><td><span class="score">1 point</span><span class="age"><a href="item?id={story_id}">1 minute ago</a></span></td></tr><tr><td></td></tr>'
                    for story_id in [123, 456]) + "</tbody></table>"
                await page.set_content(html)
                ctx = ActionExecutionContext(execution_id="hn_test", workflow=wf, step=wf.steps[0], resolved_parameters=params,
                    permissions=wf.permissions, page=page, timeout_ms=1000, allowed_origins={"https://news.ycombinator.com"})
                original = (await handle_extract(ctx)).extracted_output
                assert original.valid and len(original.value) == 2
                assert [row["story_url"] for row in original.value] == ["https://news.ycombinator.com/item?id=123", "https://news.ycombinator.com/item?id=456"]
                assert len({row["article_url"] for row in original.value}) == 1
                await page.set_content(html.replace("1 minute ago", "10 minutes ago").replace("1 point", "99 points"))
                assert (await handle_extract(ctx)).extracted_output.value == original.value
                await page.set_content(html.replace('href="item?id=123"', 'href="item?id=999"'))
                assert not (await handle_extract(ctx)).extracted_output.valid
            finally:
                await browser.close()
    asyncio.run(run())
