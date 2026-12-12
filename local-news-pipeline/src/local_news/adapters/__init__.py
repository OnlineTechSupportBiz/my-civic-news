# Copyright (c) 2026 Online Tech Suppport LLC. All rights reserved.
"""Platform adapters. Interface: list_new_documents(since) + fetch(document).

Adapters are city-config driven: platform + source_url come from the cities
table / config/cities.yaml. No city-specific logic outside config + adapters.
"""
