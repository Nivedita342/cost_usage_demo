[
  {
    "name": "Cost & Usage Observability — Architecture",
    "story": "Unity Catalog system tables (billing, query history, compute, audit) are ingested via Lakeflow/SDP into a medallion pipeline (bronze raw views → silver consumption facts → gold attribution marts). Curated Delta tables in UC power the AI/BI Cost Dashboard covering all 9 capabilities, while a Genie Agent provides natural-language investigation and policy drafting. All assets governed by UC tags and the dbu_allocations governing table.",
    "aspect": "16:9",
    "theme": "slide",
    "direction": "horizontal",
    "frame": {"title": "Cost & Usage Observability on Databricks", "subtitle": "System tables → Medallion pipeline → Dashboard + Genie"},
    "options": {"trademarkLogos": true},
    "layout": "row",
    "gap": 78,
    "align": "center",
    "nodes": [
      {
        "id": "sources",
        "type": "group",
        "layout": "column",
        "gap": 60,
        "align": "center",
        "children": [
          {
            "id": "src-billing",
            "type": "source",
            "label": "system.billing",
            "icon": "file:db/file-currency-usd"
          },
          {
            "id": "src-query",
            "type": "source",
            "label": "system.query.history",
            "icon": "file:db/file-search"
          },
          {
            "id": "src-compute",
            "type": "source",
            "label": "system.compute.usage",
            "icon": "file:db/file-server"
          },
          {
            "id": "src-audit",
            "type": "source",
            "label": "system.access.audit",
            "icon": "file:db/file-shield-check"
          }
        ]
      },
      {
        "id": "platform-box",
        "type": "box",
        "z": -1,
        "layout": "row",
        "gap": 49,
        "align": "center",
        "pad": 40,
        "children": [
          {
            "id": "platform-stack",
            "type": "group",
            "layout": "column",
            "gap": 23,
            "align": "start",
            "children": [
              {
                "id": "db-platform",
                "type": "db-platform"
              },
              {
                "id": "sql-lakehouse",
                "type": "sql-lakehouse"
              },
              {
                "id": "flow",
                "type": "group",
                "layout": "row",
                "gap": 78,
                "align": "center",
                "children": [
                  {
                    "id": "lakeflow-genie-block",
                    "type": "lakeflow-genie-block",
                    "track": "line-lakeflow-genie-block"
                  },
                  {
                    "id": "consumers",
                    "type": "group",
                    "layout": "column",
                    "gap": 60,
                    "align": "center",
                    "children": [
                      {
                        "id": "ai-bi-dashboard",
                        "type": "ai-bi-dashboard"
                      },
                      {
                        "id": "genie",
                        "type": "genie",
                        "track": "line-lakeflow-genie-block"
                      }
                    ]
                  }
                ]
              },
              {
                "id": "governance-block",
                "type": "governance-block"
              }
            ]
          },
          {
            "id": "genie-one",
            "type": "genie-one",
            "rot": 90,
            "track": "line-lakeflow-genie-block"
          }
        ]
      }
    ],
    "edges": [
      {
        "id": "e-billing",
        "from": "src-billing",
        "to": "lakeflow-genie-block@in-lakeflow-connect",
        "flow": true
      },
      {
        "id": "e-query",
        "from": "src-query",
        "to": "lakeflow-genie-block@in-lakeflow-connect",
        "flow": true
      },
      {
        "id": "e-compute",
        "from": "src-compute",
        "to": "lakeflow-genie-block@in-lakeflow-connect",
        "flow": true
      },
      {
        "id": "e-audit",
        "from": "src-audit",
        "to": "lakeflow-genie-block@in-lakeflow-connect",
        "flow": true
      },
      {
        "id": "e-ingest",
        "from": "lakeflow-genie-block",
        "to": "sql-lakehouse",
        "flow": true
      },
      {
        "id": "e-dashboard",
        "from": "sql-lakehouse",
        "to": "ai-bi-dashboard",
        "flow": true
      },
      {
        "id": "e-genie",
        "from": "sql-lakehouse",
        "to": "genie",
        "flow": true
      },
      {
        "id": "e-user-genie",
        "from": "genie-one",
        "to": "genie"
      },
      {
        "id": "e-user-dashboard",
        "from": "genie-one",
        "to": "ai-bi-dashboard"
      }
    ]
  }
]
