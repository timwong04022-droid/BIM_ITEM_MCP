---
title: AI-Ready BIM Family Library MCP
emoji: 🏗️
colorFrom: blue
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
license: mit
---

# AI-Ready BIM Family Library MCP

Zero-install Remote MCP Server exposing sanitized, AI-Ready Revit BIM families with Placement Contracts, bilingual EN/ZH search, Room Kits, and Polar.sh Pro Vault unlock backed by Hugging Face Datasets.

## Connect from Claude Desktop / Cursor / Antigravity

```json
{
  "mcpServers": {
    "ai-ready-bim-families": {
      "url": "https://<your-space>.hf.space/mcp",
      "headers": {
        "Authorization": "Bearer YOUR_OPTIONAL_POLAR_LICENSE_KEY"
      }
    }
  }
}
```

## Space Secrets to Configure (Free Tier, No Credit Card Needed)
- `HF_PUBLIC_REPO`: `<yourname>/ai-ready-bim-free` (Public Dataset: free MIT `.rfa` + thumbnails)
- `HF_PRIVATE_REPO`: `<yourname>/ai-ready-bim-pro` (Private Dataset: Pro Vault `.rfa`)
- `HF_TOKEN`: Read-only Hugging Face token with access to `HF_PRIVATE_REPO`
- `POLAR_ORGANIZATION_ID`: Your Polar.sh Organization ID
- `POLAR_CHECKOUT_URL`: Your Polar.sh checkout link
- `DAILY_PRO_LIMIT`: `50` (anti-scraper daily download cap per license key)
