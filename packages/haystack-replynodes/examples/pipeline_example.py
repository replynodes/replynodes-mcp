"""Fetch a page and search companies with ReplyNodes inside a Haystack pipeline.

Requires an API key (a free key with 500 credits: https://platform.replynodes.com/api-keys):

    export REPLYNODES_API_KEY="your-key"
    python examples/pipeline_example.py
"""

import os

from haystack import Pipeline

from replynodes_haystack import ReplyNodesCompanySearch, ReplyNodesFetcher


def main() -> None:
    if not os.environ.get("REPLYNODES_API_KEY"):
        raise SystemExit(
            "Set REPLYNODES_API_KEY first (free key: https://platform.replynodes.com/api-keys)."
        )

    pipe = Pipeline()
    pipe.add_component("fetcher", ReplyNodesFetcher())
    pipe.add_component("companies", ReplyNodesCompanySearch())

    result = pipe.run(
        {
            "fetcher": {"urls": ["https://n8n.io"]},
            "companies": {"query": "carbon accounting"},
        }
    )

    for doc in result["fetcher"]["documents"]:
        print(doc.meta.get("url"), "-", doc.meta.get("title"))
        print(doc.content[:300], "\n")

    for company in result["companies"]["companies"][:5]:
        print(company.get("name"), company.get("domain"))


if __name__ == "__main__":
    main()
