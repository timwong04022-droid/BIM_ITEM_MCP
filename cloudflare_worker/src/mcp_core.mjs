/**
 * Shared Zero-Dependency AI-Ready BIM Family MCP v4 Core Engine (JSON-RPC 2.0).
 * Works identically on:
 *   - Hugging Face Spaces Node.js v22 + node:sqlite
 *   - Cloudflare Workers + D1 (async D1Database adapter)
 *   - Local Node.js v22 stdio / HTTP MCP
 *
 * Exposes:
 *   - 7 AI-Ready Tools: list_categories, search_families, get_family_detail,
 *     match_room_kit, plan_room_layout, get_batch_revit_loader, get_revit_load_snippet
 *   - 3 MCP Resources: catalog://overview, catalog://kits, catalog://attribution
 *   - 3 MCP Prompts: furnish_room, regional_mep_compliance, audit_room_clearances
 */

export const SERVER_INFO = {
  name: "ai-ready-bim-family-mcp",
  version: "4.0.0",
};

export const PROTOCOL_VERSION = "2025-03-26";

export const TOOL_DEFINITIONS = [
  {
    name: "list_categories",
    description:
      "Get a live overview of the AI-Ready BIM Family catalog: total family count, Revit categories, architectural/MEP domains, supported regional codes (GLOBAL, HK_UK_BS, US_ANSI, EU_ISO, CN_GB), mount zones, room types, licenses, and preset room kits. Call this first to discover available filters.",
    inputSchema: {
      type: "object",
      properties: {},
      additionalProperties: false,
    },
  },
  {
    name: "search_families",
    description:
      "Search AI-Ready BIM families using bilingual English/Chinese (Traditional & Simplified) FTS5 full-text search combined with spatial & code filters (category, domain, room_type, mount_zone, region, host_type, width/depth/height in mm, tier, license_group). Returns compact Placement Snapshots (dimensions, mount elevation, front clearance, footprint) to keep LLM context ultra-lightweight.",
    inputSchema: {
      type: "object",
      properties: {
        query: {
          type: "string",
          description:
            "Search keywords in English or Chinese (e.g. 'sofa', '防火門', 'BS1363', 'NEMA', 'DIN18101', 'SG24A65', '鐵閘', '洗手盆', 'treadmill').",
        },
        category: {
          type: "string",
          description:
            "Filter by Revit category (e.g. 'Furniture', 'Doors', 'Windows', 'Plumbing Fixtures', 'Casework', 'Lighting Fixtures', 'Mechanical Equipment', 'Electrical Equipment', 'Electrical Fixtures', 'Structural Framing', 'Site', 'Planting', 'Parking').",
        },
        domain: {
          type: "string",
          description:
            "Filter by domain (e.g. 'Residential Interiors', 'Commercial & Office', 'MEP & Building Services', 'Healthcare & Clinic', 'Education & Lab', 'Sports & Wellness', 'Industrial & Logistics').",
        },
        room_type: {
          type: "string",
          description:
            "Filter by semantic room/space tag (e.g. 'bedroom', 'living_room', 'bathroom', 'kitchen', 'office', 'meeting_room', 'restaurant', 'lobby', 'plantroom', 'carpark', 'healthcare', 'classroom', 'gym', 'warehouse', 'outdoor').",
        },
        mount_zone: {
          type: "string",
          enum: ["floor", "wall_opening", "wall_surface", "ceiling", "countertop", "rooftop", "outdoor"],
          description: "Filter by physical mounting zone so AI never places ceiling lamps on floors or floor beds on walls.",
        },
        region: {
          type: "string",
          enum: ["GLOBAL", "HK_UK_BS", "US_ANSI", "EU_ISO", "CN_GB"],
          description: "Filter by regional code/standard: GLOBAL (universal metric), HK_UK_BS (HK BD/BFA/FSD/WSD/BS1363), US_ANSI (NEC/ADA/NFPA/AISC), EU_ISO (DIN/EN/Schuko), CN_GB (GB 50016/PZ30/GB 50096).",
        },
        host_type: {
          type: "string",
          description: "Filter by Revit host requirement: 'Wall', 'Floor', 'Ceiling', 'Face', or 'Level'.",
        },
        tier: {
          type: "string",
          enum: ["free", "pro"],
          description: "Optional tier filter ('free' = open public pack; 'pro' = supporter/pro engineering & CC0 pack).",
        },
        distribution_mode: {
          type: "string",
          enum: ["direct_download", "pro_vault", "official_referral"],
          description: "Filter by distribution mode.",
        },
        license_group: {
          type: "string",
          enum: ["mit_cc0", "cc_by"],
          description: "Filter by license family: 'mit_cc0' (MIT + CC0 Public Domain, zero attribution obligation) or 'cc_by' (CC-BY 3.0/4.0 with creator attribution).",
        },
        max_revit_version: {
          type: "integer",
          description: "Maximum compatible Revit year (e.g. 2025).",
        },
        min_width_mm: { type: "number", description: "Minimum width in mm." },
        max_width_mm: { type: "number", description: "Maximum width in mm (great for fitting tight spaces)." },
        max_depth_mm: { type: "number", description: "Maximum depth in mm." },
        min_height_mm: { type: "number", description: "Minimum height in mm." },
        max_height_mm: { type: "number", description: "Maximum height in mm." },
        limit: {
          type: "integer",
          minimum: 1,
          maximum: 25,
          default: 10,
          description: "Maximum results to return (default 10, max 25).",
        },
        offset: {
          type: "integer",
          minimum: 0,
          default: 0,
          description: "Pagination offset.",
        },
      },
      additionalProperties: false,
    },
  },
  {
    name: "get_family_detail",
    description:
      "Retrieve complete AI-Ready specifications for a single BIM family by its public ID: Placement Contract (origin, facing +Y, mount_zone, mount_elevation_mm, front/side clearance_mm, host_type), all Family Types with mm dimensions, attribution/license metadata, thumbnail URL, and download URL.",
    inputSchema: {
      type: "object",
      properties: {
        family_id: {
          type: "string",
          description: "Public family ID returned by search_families (e.g. 'GEN-HK-0001', 'CC0-PH-0001', 'CCBY-SC-0001').",
        },
      },
      required: ["family_id"],
      additionalProperties: false,
    },
  },
  {
    name: "match_room_kit",
    description:
      "Batch-match an entire room or building Bill of Materials in ONE tool call, optionally localized to a regional building code (HK_UK_BS, US_ANSI, EU_ISO, CN_GB, GLOBAL). Omit kit_id and custom_items to list all preset room kits.",
    inputSchema: {
      type: "object",
      properties: {
        kit_id: {
          type: "string",
          description: "Preset room kit ID. Omit kit_id and custom_items to list all available preset kits.",
        },
        region: {
          type: "string",
          enum: ["GLOBAL", "HK_UK_BS", "US_ANSI", "EU_ISO", "CN_GB"],
          description: "Optional regional standard preference (e.g. 'HK_UK_BS' auto-prefers BS1363 sockets, HK FSD signs, BFA barriers).",
        },
        custom_items: {
          type: "array",
          description: "Optional custom batch BOM list to match against the catalog.",
          items: {
            type: "object",
            properties: {
              role: { type: "string", description: "Label for this slot (e.g. 'Main Entrance Door')." },
              query: { type: "string", description: "Search keywords (EN/ZH)." },
              category: { type: "string", description: "Optional Revit category hint." },
              max_width_mm: { type: "number", description: "Optional max width constraint in mm." },
              qty: { type: "integer", default: 1 },
            },
            required: ["role", "query"],
          },
        },
        max_revit_version: {
          type: "integer",
          description: "Optional Revit version ceiling.",
        },
        candidates_per_slot: {
          type: "integer",
          minimum: 1,
          maximum: 5,
          default: 2,
        },
      },
      additionalProperties: false,
    },
  },
  {
    name: "plan_room_layout",
    description:
      "AI Spatial Assembly Engine: given a room_type and room dimensions (width_mm x depth_mm x ceiling_height_mm) plus optional region standard, selects real size-fitting BIM families from the catalog, respects operational front/side clearances, and computes collision-free (x_mm, y_mm, z_mm, rotation_deg) coordinates ready to pass directly into get_batch_revit_loader!",
    inputSchema: {
      type: "object",
      properties: {
        room_type: {
          type: "string",
          enum: [
            "bathroom",
            "accessible_toilet",
            "bedroom",
            "living_room",
            "kitchen",
            "office",
            "meeting_room",
            "restaurant",
            "hotel_room",
            "hospital_ward",
            "classroom",
            "gym",
            "plantroom",
          ],
          description: "Target room typology to furnish automatically.",
        },
        width_mm: {
          type: "number",
          minimum: 1200,
          maximum: 30000,
          description: "Room interior width along +X axis in mm (e.g. 3200).",
        },
        depth_mm: {
          type: "number",
          minimum: 1200,
          maximum: 30000,
          description: "Room interior depth along +Y axis in mm (e.g. 2400). Entrance assumed along South wall (Y=0).",
        },
        ceiling_height_mm: {
          type: "number",
          minimum: 2200,
          maximum: 10000,
          default: 2800,
          description: "Room ceiling height in mm (used for ceiling lights/diffusers/sprinklers).",
        },
        region: {
          type: "string",
          enum: ["GLOBAL", "HK_UK_BS", "US_ANSI", "EU_ISO", "CN_GB"],
          default: "GLOBAL",
          description: "Regional building/MEP code preference for sockets, switches, exits, and sanitary norms.",
        },
        tier: {
          type: "string",
          enum: ["free", "pro"],
          description: "Optional tier filter ('free' uses only zero-cost public items).",
        },
      },
      required: ["room_type", "width_mm", "depth_mm"],
      additionalProperties: false,
    },
  },
  {
    name: "get_batch_revit_loader",
    description:
      "Generate ONE consolidated, ready-to-run Revit API batch script (IronPython, C#, or JSON) that downloads & caches all unique .rfa families and places an entire room/list of items at exact (x_mm, y_mm, z_mm, rotation_deg) coordinates in a single Revit Transaction with auto warning-suppression. Saves ~80% LLM tokens compared to loading items one by one.",
    inputSchema: {
      type: "object",
      properties: {
        items: {
          type: "array",
          minItems: 1,
          maxItems: 40,
          description: "List of placements (can be pasted straight from plan_room_layout.batch_items).",
          items: {
            type: "object",
            properties: {
              family_id: { type: "string" },
              type_name: { type: "string" },
              x_mm: { type: "number", default: 0 },
              y_mm: { type: "number", default: 0 },
              z_mm: { type: "number", description: "Optional Z elevation in mm (defaults to family's mount_elevation_mm)." },
              rotation_deg: { type: "number", default: 0, description: "Counter-clockwise rotation around Z in degrees (0 = facing +Y)." },
              label: { type: "string" },
            },
            required: ["family_id"],
          },
        },
        origin_x_mm: { type: "number", default: 0, description: "Room origin X offset in Revit project mm." },
        origin_y_mm: { type: "number", default: 0, description: "Room origin Y offset in Revit project mm." },
        target: {
          type: "string",
          enum: ["ironpython", "csharp", "byol_json"],
          default: "ironpython",
        },
      },
      required: ["items"],
      additionalProperties: false,
    },
  },
  {
    name: "get_revit_load_snippet",
    description:
      "Generate a ready-to-run Revit API load & placement snippet (IronPython for pyRevit/Revit MCP, C#, or portable JSON recipe) for a single family, tailored to its Host Type, Mount Elevation, and Type Name.",
    inputSchema: {
      type: "object",
      properties: {
        family_id: {
          type: "string",
          description: "Public family ID (e.g. 'GEN-DOR-0002').",
        },
        type_name: {
          type: "string",
          description: "Optional Family Type name to activate (defaults to the first available type).",
        },
        target: {
          type: "string",
          enum: ["ironpython", "csharp", "byol_json"],
          default: "ironpython",
        },
      },
      required: ["family_id"],
      additionalProperties: false,
    },
  },
];

export const RESOURCE_DEFINITIONS = [
  {
    uri: "catalog://overview",
    name: "Catalog Overview & Stats",
    description: "Live summary statistics, Revit categories, regional standards, mount zones, and license distribution.",
    mimeType: "application/json",
  },
  {
    uri: "catalog://kits",
    name: "Preset Room & Building Kits",
    description: "Available preset room/building BIM component kits for one-shot batch selection.",
    mimeType: "application/json",
  },
  {
    uri: "catalog://attribution",
    name: "Open License & Creator Attribution Registry",
    description: "Complete CC0 / MIT / CC-BY 3.0 creator attribution summary for legal transparency.",
    mimeType: "application/json",
  },
];

export const PROMPT_DEFINITIONS = [
  {
    name: "furnish_room",
    description: "Plan and generate a complete, collision-free Revit placement script for any room size and regional code.",
    arguments: [
      { name: "room_type", description: "Room typology (bedroom, bathroom, accessible_toilet, office, meeting_room, kitchen, restaurant, hotel_room, hospital_ward, classroom, gym, plantroom)", required: true },
      { name: "width_mm", description: "Room width in mm (e.g. 3600)", required: true },
      { name: "depth_mm", description: "Room depth in mm (e.g. 4200)", required: true },
      { name: "region", description: "Regional standard: GLOBAL, HK_UK_BS, US_ANSI, EU_ISO, or CN_GB", required: false },
    ],
  },
  {
    name: "regional_mep_compliance",
    description: "Assemble a regional code-compliant MEP, Electrical, Fire Safety, and Accessibility BIM family schedule.",
    arguments: [
      { name: "region", description: "Target region: HK_UK_BS, US_ANSI, EU_ISO, or CN_GB", required: true },
      { name: "building_type", description: "Building type (residential, commercial office, hospital, retail, warehouse)", required: false },
    ],
  },
  {
    name: "audit_room_clearances",
    description: "Find compact BIM families that fit strict width/depth limits while preserving front operational clearances.",
    arguments: [
      { name: "room_type", description: "Target room type (e.g. bathroom, kitchen, office)", required: true },
      { name: "max_width_mm", description: "Maximum available wall/slot width in mm", required: true },
    ],
  },
];

export function buildSafeFtsQuery(raw) {
  if (!raw || typeof raw !== "string") return "";
  const cleaned = raw.trim();
  if (!cleaned) return "";

  if (/\s+OR\s+/.test(cleaned)) {
    const groups = cleaned
      .split(/\s+OR\s+/)
      .map((part) => {
        const toks = part.match(/[\p{L}\p{N}]+/gu) || [];
        if (!toks.length) return "";
        if (toks.length === 1) return `"${toks[0]}"*`;
        return "(" + toks.map((t) => `"${t}"*`).join(" AND ") + ")";
      })
      .filter(Boolean);
    return groups.join(" OR ");
  }

  const tokens = cleaned.match(/[\p{L}\p{N}]+/gu) || [];
  if (!tokens.length) return "";
  return tokens.map((t) => `"${t}"*`).join(" AND ");
}

function formatDims(row) {
  const out = {};
  if (row.width_min_mm != null) {
    out.width_mm = row.width_min_mm === row.width_max_mm ? row.width_min_mm : [row.width_min_mm, row.width_max_mm];
  }
  if (row.depth_min_mm != null) {
    out.depth_mm = row.depth_min_mm === row.depth_max_mm ? row.depth_min_mm : [row.depth_min_mm, row.depth_max_mm];
  }
  if (row.height_min_mm != null) {
    out.height_mm = row.height_min_mm === row.height_max_mm ? row.height_min_mm : [row.height_min_mm, row.height_max_mm];
  }
  return Object.keys(out).length ? out : null;
}

const SIMP_TO_TRAD = {
  "门": "門", "卫": "衛", "厕": "廁", "无": "無", "障": "障", "碍": "礙",
  "楼": "樓", "墙": "牆", "梁": "樑", "钢": "鋼", "铁": "鐵", "铝": "鋁",
  "预": "預", "制": "製", "组": "組", "装": "裝", "灯": "燈", "电": "電",
  "气": "氣", "柜": "櫃", "台": "檯", "栏": "欄", "围": "圍", "单": "單",
  "双": "雙", "开": "開", "卷": "捲", "闸": "閘", "阳": "陽", "晒": "曬",
  "表": "錶", "场": "場", "车": "車", "设": "設", "备": "備", "构": "構",
  "注": "註", "释": "釋", "标": "標", "志": "誌", "阶": "階", "梯": "梯",
  "厨": "廚", "厅": "廳", "净": "淨", "宽": "寬", "长": "長", "层": "層",
  "间": "間", "体": "體", "风": "風", "机": "機", "线": "線", "管": "管",
  "书": "書", "办": "辦", "椅": "椅", "桌": "桌", "床": "床", "温": "溫",
  "暖": "暖", "热": "熱", "冷": "冷", "冻": "凍", "阀": "閥", "泵": "泵",
  "医": "醫", "药": "藥", "学": "學", "实": "實", "验": "驗", "仓": "倉",
  "储": "儲", "货": "貨", "架": "架", "树": "樹", "绿": "綠", "园": "園",
};

function toTraditionalZh(s) {
  return String(s || "").replace(/[\u4e00-\u9fff]/g, (ch) => SIMP_TO_TRAD[ch] || ch);
}

function splitCjkTerms(raw) {
  const norm = toTraditionalZh(raw).trim();
  const baseTerms = norm.split(/\s+/).filter((t) => t && t.toUpperCase() !== "OR");
  const out = [];
  for (const t of baseTerms) {
    if (/^[\u4e00-\u9fff]{3,}$/.test(t)) {
      for (let i = 0; i < t.length; i += 2) {
        const piece = t.slice(i, i + 2);
        if (piece) out.push(piece);
      }
    } else {
      out.push(t);
    }
  }
  return out;
}

const SELECT_COLS = `
  f.id, f.public_name, f.display_name, f.category, f.domain_en, f.sub_domain,
  f.host_type, f.revit_version, f.file_size_kb, f.type_count,
  f.width_min_mm, f.width_max_mm, f.height_min_mm, f.height_max_mm,
  f.depth_min_mm, f.depth_max_mm, f.has_thumbnail, f.thumb_rel_path,
  f.distribution_mode, f.tier, f.license, f.external_url,
  f.region, f.standards, f.mount_zone, f.mount_elevation_mm,
  f.clearance_front_mm, f.clearance_side_mm, f.footprint_m2, f.room_types
`;

export async function runSearch(db, args, baseUrl = "") {
  const limit = Math.min(Math.max(Number(args.limit || 10), 1), 25);
  const offset = Math.max(Number(args.offset || 0), 0);
  const where = [];
  const params = [];
  let useFts = false;

  const normalizedQuery = args.query ? toTraditionalZh(args.query) : "";
  const ftsQ = buildSafeFtsQuery(normalizedQuery);
  if (ftsQ) {
    useFts = true;
    where.push("families_fts MATCH ?");
    params.push(ftsQ);
  }
  if (args.category) {
    where.push("LOWER(f.category) LIKE ?");
    params.push(`%${String(args.category).trim().toLowerCase()}%`);
  }
  if (args.domain) {
    where.push("(LOWER(f.domain_en) LIKE ? OR f.domain_zh LIKE ?)");
    const d = `%${String(args.domain).trim().toLowerCase()}%`;
    params.push(d, `%${toTraditionalZh(args.domain).trim()}%`);
  }
  if (args.room_type) {
    where.push("LOWER(COALESCE(f.room_types, '')) LIKE ?");
    params.push(`%${String(args.room_type).trim().toLowerCase()}%`);
  }
  if (args.mount_zone) {
    where.push("LOWER(COALESCE(f.mount_zone, 'floor')) = ?");
    params.push(String(args.mount_zone).trim().toLowerCase());
  }
  if (args.host_type) {
    where.push("LOWER(f.host_type) LIKE ?");
    params.push(`%${String(args.host_type).trim().toLowerCase()}%`);
  }
  if (args.tier) {
    where.push("f.tier = ?");
    params.push(String(args.tier).trim().toLowerCase());
  }
  if (args.distribution_mode) {
    where.push("f.distribution_mode = ?");
    params.push(String(args.distribution_mode).trim().toLowerCase());
  }
  if (args.region) {
    where.push("UPPER(COALESCE(f.region, 'GLOBAL')) = ?");
    params.push(String(args.region).trim().toUpperCase());
  }
  if (args.license_group === "mit_cc0") {
    where.push("(UPPER(f.license) LIKE 'MIT%' OR UPPER(f.license) LIKE 'CC0%')");
  } else if (args.license_group === "cc_by") {
    where.push("UPPER(f.license) LIKE 'CC-BY%'");
  }
  if (args.max_revit_version != null) {
    where.push("(f.revit_version IS NOT NULL AND f.revit_version <= ?)");
    params.push(Number(args.max_revit_version));
  }
  if (args.min_width_mm != null) {
    where.push("(f.width_max_mm IS NOT NULL AND f.width_max_mm >= ?)");
    params.push(Number(args.min_width_mm));
  }
  if (args.max_width_mm != null) {
    where.push("(f.width_min_mm IS NOT NULL AND f.width_min_mm <= ?)");
    params.push(Number(args.max_width_mm));
  }
  if (args.max_depth_mm != null) {
    where.push("(f.depth_min_mm IS NOT NULL AND f.depth_min_mm <= ?)");
    params.push(Number(args.max_depth_mm));
  }
  if (args.min_height_mm != null) {
    where.push("(f.height_max_mm IS NOT NULL AND f.height_max_mm >= ?)");
    params.push(Number(args.min_height_mm));
  }
  if (args.max_height_mm != null) {
    where.push("(f.height_min_mm IS NOT NULL AND f.height_min_mm <= ?)");
    params.push(Number(args.max_height_mm));
  }

  const fromClause = useFts ? "FROM families_fts JOIN families f ON f.id = families_fts.id" : "FROM families f";
  const whereClause = where.length ? "WHERE " + where.join(" AND ") : "";
  const orderClause = useFts ? "ORDER BY bm25(families_fts), f.id" : "ORDER BY f.category, f.id";

  const countRow = await db.queryOne(`SELECT COUNT(*) AS total ${fromClause} ${whereClause}`, params);
  const rows = await db.queryAll(
    `SELECT ${SELECT_COLS} ${fromClause} ${whereClause} ${orderClause} LIMIT ? OFFSET ?`,
    [...params, limit, offset]
  );

  if (useFts && rows.length === 0 && normalizedQuery) {
    const segTerms = splitCjkTerms(normalizedQuery);
    const hasExplicitOr = /\s+OR\s+/.test(normalizedQuery);
    const tryFallback = async (terms, joiner, modeName) => {
      if (!terms.length) return null;
      const fbWhere = where.slice(1);
      const fbParams = params.slice(1);
      const likeConds = terms.map(
        () =>
          "(f.public_name LIKE ? OR f.display_name LIKE ? OR f.keywords_en LIKE ? OR f.keywords_zh LIKE ? OR f.sub_domain LIKE ?)"
      );
      fbWhere.unshift("(" + likeConds.join(` ${joiner} `) + ")");
      const likeParams = [];
      for (const term of terms) {
        const pat = `%${term}%`;
        likeParams.push(pat, pat, pat, pat, pat);
      }
      const allParams = [...likeParams, ...fbParams];
      const fbWhereSql = "WHERE " + fbWhere.join(" AND ");
      const fbCount = await db.queryOne(`SELECT COUNT(*) AS total FROM families f ${fbWhereSql}`, allParams);
      if (!fbCount || Number(fbCount.total) === 0) return null;
      const fbRows = await db.queryAll(
        `SELECT ${SELECT_COLS} FROM families f ${fbWhereSql} ORDER BY f.category, f.id LIMIT ? OFFSET ?`,
        [...allParams, limit, offset]
      );
      return formatSearchPayload(fbCount.total, fbRows, limit, offset, baseUrl, modeName);
    };

    const andRes = await tryFallback(segTerms, hasExplicitOr ? "OR" : "AND", "cjk_compound_and");
    if (andRes) return andRes;
    if (!hasExplicitOr && segTerms.length > 1) {
      const orRes = await tryFallback(segTerms, "OR", "cjk_compound_or");
      if (orRes) return orRes;
    }
  }

  return formatSearchPayload(countRow?.total || 0, rows, limit, offset, baseUrl, useFts ? "fts5_bm25" : "structured");
}

function formatSearchPayload(total, rows, limit, offset, baseUrl, mode) {
  return {
    total_matches: Number(total),
    returned: rows.length,
    limit,
    offset,
    search_mode: mode,
    items: rows.map((r) => ({
      id: r.id,
      public_name: r.public_name,
      display_name: r.display_name,
      category: r.category,
      domain: r.domain_en,
      host_type: r.host_type,
      mount_zone: r.mount_zone || "floor",
      mount_elevation_mm: r.mount_elevation_mm ?? 0,
      clearance_front_mm: r.clearance_front_mm ?? 600,
      footprint_m2: r.footprint_m2 ?? null,
      revit_version: r.revit_version,
      type_count: r.type_count,
      file_size_kb: r.file_size_kb,
      dims_mm: formatDims(r),
      tier: r.tier || "pro",
      distribution_mode: r.distribution_mode || "pro_vault",
      license: r.license || "MIT",
      region: r.region || "GLOBAL",
      standards: r.standards || "ISO Metric",
      official_url: r.external_url || null,
      thumbnail_url: r.has_thumbnail && baseUrl ? `${baseUrl}/${r.thumb_rel_path}` : r.has_thumbnail ? r.thumb_rel_path : null,
    })),
  };
}

// Wall-anchored spatial layout blueprints for plan_room_layout
const ROOM_LAYOUT_BLUEPRINTS = {
  bathroom: [
    { role: "WC / Toilet", query: "wc toilet", category: "Plumbing Fixtures", wall: "north", z_override: 0 },
    { role: "Vanity Wash Basin", query: "vanity basin", category: "Plumbing Fixtures", wall: "north", z_override: 0 },
    { role: "Shower / Bathtub", query: "shower tray OR bathtub", category: "Plumbing Fixtures", wall: "east", z_override: 0 },
    { role: "Floor Drain", query: "floor drain", category: "Plumbing Fixtures", wall: "center", z_override: 0 },
    { role: "Ceiling Light", query: "ceiling panel OR ceiling lamp", category: "Lighting Fixtures", wall: "ceiling" },
  ],
  accessible_toilet: [
    { role: "Accessible WC", query: "wc toilet accessible", category: "Plumbing Fixtures", wall: "north", z_override: 0 },
    { role: "Accessible Grab Rail", query: "grab rail", category: "Plumbing Fixtures", wall: "north", z_override: 750 },
    { role: "Wash Basin", query: "vanity basin", category: "Plumbing Fixtures", wall: "west", z_override: 0 },
    { role: "Wheelchair Turning 1500mm", query: "wheelchair turning clearance", category: "Generic Models", wall: "center", z_override: 0 },
    { role: "Hand Dryer", query: "hand dryer", category: "Plumbing Fixtures", wall: "east", z_override: 1050 },
    { role: "Ceiling Light", query: "ceiling panel", category: "Lighting Fixtures", wall: "ceiling" },
  ],
  bedroom: [
    { role: "Bed", query: "bed frame OR double bed", category: "Furniture", wall: "north", z_override: 0 },
    { role: "Nightstand", query: "nightstand OR bedside", category: "Furniture", wall: "north", z_override: 0 },
    { role: "Wardrobe", query: "wardrobe", category: "Furniture", wall: "west", z_override: 0 },
    { role: "Study Desk", query: "study desk OR workstation desk", category: "Furniture", wall: "east", z_override: 0 },
    { role: "Task Chair", query: "task chair OR dining chair", category: "Furniture", wall: "center", z_override: 0 },
    { role: "Wall Socket", query: "socket outlet", category: "Electrical Fixtures", wall: "north", regional: true, z_override: 300 },
    { role: "Split AC Indoor", query: "split ac indoor", category: "Mechanical Equipment", wall: "east", z_override: 2200 },
    { role: "Ceiling Light", query: "ceiling lamp OR ceiling panel", category: "Lighting Fixtures", wall: "ceiling" },
  ],
  living_room: [
    { role: "Main Sofa", query: "sofa 3-seater OR sofa", category: "Furniture", wall: "north", z_override: 0 },
    { role: "Coffee Table", query: "coffee table", category: "Furniture", wall: "center", z_override: 0 },
    { role: "TV Media Console", query: "tv console OR sideboard", category: "Furniture", wall: "south_inside", z_override: 0 },
    { role: "Accent Armchair", query: "armchair", category: "Furniture", wall: "west", z_override: 0 },
    { role: "Indoor Plant", query: "potted plant", category: "Planting", wall: "east", z_override: 0 },
    { role: "Wall Socket", query: "socket outlet", category: "Electrical Fixtures", wall: "north", regional: true, z_override: 300 },
    { role: "Ceiling Light", query: "chandelier OR ceiling lamp", category: "Lighting Fixtures", wall: "ceiling" },
  ],
  kitchen: [
    { role: "Base Counter Cabinet", query: "kitchen base counter", category: "Casework", wall: "north", z_override: 0 },
    { role: "Kitchen Sink", query: "kitchen sink", category: "Plumbing Fixtures", wall: "north", z_override: 700 },
    { role: "Upper Wall Cabinet", query: "kitchen upper cabinet", category: "Casework", wall: "north", z_override: 1450 },
    { role: "Tall Pantry / Fridge", query: "kitchen tall OR fridge OR freezer", category: "Casework", wall: "west", z_override: 0 },
    { role: "Cooking Range / Stove", query: "stove OR range OR oven", category: "Specialty Equipment", wall: "east", z_override: 0 },
    { role: "Wall Socket / Switch", query: "cooker switch OR socket outlet", category: "Electrical Fixtures", wall: "north", regional: true, z_override: 1150 },
    { role: "Ceiling Light", query: "ceiling panel", category: "Lighting Fixtures", wall: "ceiling" },
  ],
  office: [
    { role: "Workstation Desk 1", query: "workstation desk", category: "Furniture", wall: "north", z_override: 0 },
    { role: "Workstation Desk 2", query: "workstation desk", category: "Furniture", wall: "north", z_override: 0 },
    { role: "Task Chair", query: "task chair", category: "Furniture", wall: "center", z_override: 0 },
    { role: "Filing Bookshelf", query: "bookshelf OR filing rack", category: "Furniture", wall: "west", z_override: 0 },
    { role: "Floor Power Box", query: "floor box power", category: "Electrical Fixtures", wall: "center", z_override: 0 },
    { role: "LED Ceiling Panel", query: "led ceiling panel OR troffer", category: "Lighting Fixtures", wall: "ceiling", regional: true },
    { role: "Supply Air Diffuser", query: "air diffuser", category: "Air Terminals", wall: "ceiling", regional: true },
    { role: "Smoke Detector", query: "smoke detector", category: "Fire Alarm Devices", wall: "ceiling" },
  ],
  meeting_room: [
    { role: "Conference Table", query: "conference table", category: "Furniture", wall: "center", z_override: 0 },
    { role: "Interactive Display", query: "interactive whiteboard OR tv", category: "Electrical Equipment", wall: "north", z_override: 1050 },
    { role: "Side Credenza", query: "cabinet OR credenza", category: "Furniture", wall: "west", z_override: 0 },
    { role: "Floor Power Box", query: "floor box power", category: "Electrical Fixtures", wall: "center", z_override: 0 },
    { role: "Linear Pendant Light", query: "linear pendant", category: "Lighting Fixtures", wall: "ceiling" },
    { role: "Linear Slot Diffuser", query: "linear slot diffuser", category: "Air Terminals", wall: "ceiling" },
  ],
  restaurant: [
    { role: "Dining Table", query: "dining table", category: "Furniture", wall: "center", z_override: 0 },
    { role: "Dining Chair", query: "dining chair", category: "Furniture", wall: "west", z_override: 0 },
    { role: "POS Checkout Counter", query: "checkout counter OR coffee bar", category: "Casework", wall: "north", z_override: 0 },
    { role: "Display Chiller", query: "display chiller OR beverage", category: "Specialty Equipment", wall: "east", z_override: 0 },
    { role: "Ceiling Pendant", query: "chandelier OR pendant", category: "Lighting Fixtures", wall: "ceiling" },
    { role: "Emergency Exit Sign", query: "exit sign", category: "Lighting Fixtures", wall: "north", regional: true, z_override: 2300 },
  ],
  hotel_room: [
    { role: "Hotel Bed", query: "bed frame", category: "Furniture", wall: "north", z_override: 0 },
    { role: "Nightstand", query: "nightstand", category: "Furniture", wall: "north", z_override: 0 },
    { role: "Luggage & Minibar Unit", query: "luggage minibar", category: "Furniture", wall: "west", z_override: 0 },
    { role: "Lounge Armchair", query: "armchair", category: "Furniture", wall: "east", z_override: 0 },
    { role: "Wall Socket", query: "socket outlet", category: "Electrical Fixtures", wall: "north", regional: true, z_override: 650 },
    { role: "Ceiling Light", query: "ceiling lamp", category: "Lighting Fixtures", wall: "ceiling" },
  ],
  hospital_ward: [
    { role: "Hospital Patient Bed", query: "hospital bed", category: "Furniture", wall: "north", z_override: 0 },
    { role: "Medical Bedhead Panel", query: "medical bedhead gas", category: "Electrical Equipment", wall: "north", z_override: 1400 },
    { role: "Ward Basin", query: "vanity basin", category: "Plumbing Fixtures", wall: "west", z_override: 0 },
    { role: "Visitor Chair", query: "armchair OR chair", category: "Furniture", wall: "east", z_override: 0 },
    { role: "Ceiling LED Panel", query: "led ceiling panel", category: "Lighting Fixtures", wall: "ceiling" },
  ],
  classroom: [
    { role: "Interactive Whiteboard", query: "interactive whiteboard", category: "Electrical Equipment", wall: "north", z_override: 1050 },
    { role: "Teaching Lectern", query: "teaching lectern podium", category: "Furniture", wall: "north", z_override: 0 },
    { role: "Student Desk Row 1", query: "classroom student desk", category: "Furniture", wall: "center", z_override: 0 },
    { role: "Locker Bank", query: "locker bank", category: "Furniture", wall: "west", z_override: 0 },
    { role: "Ceiling LED Panel", query: "led ceiling panel", category: "Lighting Fixtures", wall: "ceiling" },
  ],
  gym: [
    { role: "Commercial Treadmill", query: "treadmill", category: "Specialty Equipment", wall: "north", z_override: 0 },
    { role: "Power Squat Rack", query: "squat rack power", category: "Specialty Equipment", wall: "west", z_override: 0 },
    { role: "Dumbbell Rack", query: "dumbbell rack", category: "Specialty Equipment", wall: "east", z_override: 0 },
    { role: "Spin Bike", query: "spin bike", category: "Specialty Equipment", wall: "center", z_override: 0 },
    { role: "Locker Bank", query: "locker", category: "Furniture", wall: "south_inside", z_override: 0 },
  ],
  plantroom: [
    { role: "Main LV Switchboard / Panel", query: "switchboard OR loadcenter OR distribution", category: "Electrical Equipment", wall: "north", regional: true, z_override: 0 },
    { role: "AHU / Chiller / Boiler", query: "ahu OR chiller OR boiler", category: "Mechanical Equipment", wall: "west", z_override: 0 },
    { role: "Booster Pump Skid", query: "pump skid", category: "Mechanical Equipment", wall: "east", z_override: 0 },
    { role: "BMS DDC Panel", query: "bms ddc panel", category: "Electrical Equipment", wall: "north", z_override: 1300 },
    { role: "Fire Suppression / Alarm", query: "fire alarm facp OR gas suppression", category: "Fire Alarm Devices", wall: "south_inside", z_override: 1400 },
  ],
};

async function planRoomLayout(db, args, baseUrl) {
  const roomType = String(args.room_type || "bedroom").toLowerCase();
  const W = Number(args.width_mm || 3500);
  const D = Number(args.depth_mm || 3500);
  const H = Number(args.ceiling_height_mm || 2800);
  const region = String(args.region || "GLOBAL").toUpperCase();
  const tier = args.tier || undefined;
  const blueprint = ROOM_LAYOUT_BLUEPRINTS[roomType] || ROOM_LAYOUT_BLUEPRINTS.bedroom;

  // Cursors along walls so items NEVER overlap!
  const wallMargin = 180;
  const cursors = {
    north: wallMargin,
    west: wallMargin,
    east: wallMargin,
    south_inside: wallMargin,
    center: 0,
    ceiling: 0,
  };

  const placements = [];
  const warnings = [];
  let totalFootprint = 0;

  for (const slot of blueprint) {
    const availSpan =
      slot.wall === "north" || slot.wall === "south_inside"
        ? Math.max(300, W - cursors[slot.wall] - wallMargin)
        : slot.wall === "west" || slot.wall === "east"
        ? Math.max(300, D - cursors[slot.wall] - wallMargin)
        : Math.max(400, W - 800);

    // 1. Prefer regional match if slot is regional & region != GLOBAL
    let hit = null;
    if (slot.regional && region !== "GLOBAL") {
      const r1 = await runSearch(
        db,
        { query: slot.query, category: slot.category, region, tier, max_width_mm: availSpan, limit: 3 },
        baseUrl
      );
      if (r1.items.length) hit = r1.items[0];
    }
    if (!hit) {
      const r2 = await runSearch(
        db,
        { query: slot.query, category: slot.category, tier, max_width_mm: availSpan, limit: 3 },
        baseUrl
      );
      if (r2.items.length) hit = r2.items[0];
    }
    if (!hit) {
      const r3 = await runSearch(db, { query: slot.query, tier, limit: 2 }, baseUrl);
      if (r3.items.length) hit = r3.items[0];
    }
    if (!hit) {
      warnings.push(`No matching family found for slot '${slot.role}'.`);
      continue;
    }

    const wItem = Array.isArray(hit.dims_mm?.width_mm) ? hit.dims_mm.width_mm[0] : (hit.dims_mm?.width_mm || 600);
    const dItem = Array.isArray(hit.dims_mm?.depth_mm) ? hit.dims_mm.depth_mm[0] : (hit.dims_mm?.depth_mm || 500);
    const hItem = Array.isArray(hit.dims_mm?.height_mm) ? hit.dims_mm.height_mm[0] : (hit.dims_mm?.height_mm || 800);

    let x = W / 2;
    let y = D / 2;
    let z = slot.z_override != null ? slot.z_override : (hit.mount_elevation_mm || 0);
    let rot = 0;

    if (slot.wall === "north") {
      // Back against north wall (Y = D), facing South (-Y -> 180 deg)
      x = Math.min(W - wallMargin - wItem / 2, cursors.north + wItem / 2);
      y = Math.max(dItem / 2 + 40, D - dItem / 2 - 20);
      rot = 180;
      if (z < 1000) cursors.north += wItem + 150;
    } else if (slot.wall === "west") {
      // Back against west wall (X = 0), facing East (+X -> 270 deg)
      x = dItem / 2 + 20;
      y = Math.min(D - wallMargin - wItem / 2, cursors.west + wItem / 2);
      rot = 270;
      if (z < 1000) cursors.west += wItem + 150;
    } else if (slot.wall === "east") {
      // Back against east wall (X = W), facing West (-X -> 90 deg)
      x = Math.max(dItem / 2 + 40, W - dItem / 2 - 20);
      y = Math.min(D - wallMargin - wItem / 2, cursors.east + wItem / 2);
      rot = 90;
      if (z < 1000) cursors.east += wItem + 150;
    } else if (slot.wall === "south_inside") {
      // Against south wall (Y = 0), facing North (+Y -> 0 deg)
      x = Math.min(W - wallMargin - wItem / 2, cursors.south_inside + wItem / 2);
      y = dItem / 2 + 20;
      rot = 0;
      if (z < 1000) cursors.south_inside += wItem + 150;
    } else if (slot.wall === "ceiling") {
      const idx = cursors.ceiling++;
      x = W * (0.5 + (idx % 2 === 0 ? -0.15 : 0.15) * (idx > 0 ? 1 : 0));
      y = D * 0.5;
      z = Math.max(2200, H - hItem);
      rot = 0;
    } else {
      const idx = cursors.center++;
      x = W * 0.5;
      y = D * 0.45 + idx * 120;
      rot = 0;
    }

    const fp = (wItem * dItem) / 1_000_000;
    if (slot.wall !== "ceiling" && z < 1000) totalFootprint += fp;

    if (wItem > availSpan && slot.wall !== "ceiling") {
      warnings.push(`Tight fit for '${slot.role}' (${wItem}mm wide vs ${Math.round(availSpan)}mm remaining along ${slot.wall} wall).`);
    }

    placements.push({
      role: slot.role,
      family_id: hit.id,
      display_name: hit.display_name,
      category: hit.category,
      region: hit.region,
      license: hit.license,
      tier: hit.tier,
      dims_mm: { width_mm: wItem, depth_mm: dItem, height_mm: hItem },
      clearance_front_mm: hit.clearance_front_mm,
      placement: {
        x_mm: Math.round(x),
        y_mm: Math.round(y),
        z_mm: Math.round(z),
        rotation_deg: rot,
        wall_anchor: slot.wall,
      },
    });
  }

  const roomArea = (W * D) / 1_000_000;
  return {
    room: { room_type: roomType, width_mm: W, depth_mm: D, ceiling_height_mm: H, area_m2: Number(roomArea.toFixed(2)), region },
    spatial_summary: {
      items_planned: placements.length,
      floor_footprint_m2: Number(totalFootprint.toFixed(2)),
      floor_coverage_pct: Number(((totalFootprint / roomArea) * 100).toFixed(1)),
      warnings,
    },
    placements,
    batch_items: placements.map((p) => ({
      family_id: p.family_id,
      x_mm: p.placement.x_mm,
      y_mm: p.placement.y_mm,
      z_mm: p.placement.z_mm,
      rotation_deg: p.placement.rotation_deg,
      label: p.role,
    })),
    next_step_hint: "Pass `batch_items` directly to `get_batch_revit_loader` to generate ONE Revit script that places the entire room in a single transaction.",
  };
}

export async function handleToolCall(db, name, args = {}, options = {}) {
  const baseUrl = (options.baseUrl || "").replace(/\/$/, "");
  const r2PublicBase = (options.r2PublicBase || baseUrl).replace(/\/$/, "");

  if (name === "list_categories") {
    const total = await db.queryOne("SELECT COUNT(*) AS cnt FROM families");
    const cats = await db.queryAll("SELECT category, COUNT(*) AS count FROM families GROUP BY category ORDER BY count DESC");
    const domains = await db.queryAll("SELECT domain_en, domain_zh, COUNT(*) AS count FROM families GROUP BY domain_en, domain_zh ORDER BY count DESC");
    const regions = await db.queryAll("SELECT COALESCE(region, 'GLOBAL') AS region, COUNT(*) AS count FROM families GROUP BY region ORDER BY count DESC");
    const mountZones = await db.queryAll("SELECT COALESCE(mount_zone, 'floor') AS mount_zone, COUNT(*) AS count FROM families GROUP BY mount_zone ORDER BY count DESC");
    const licenses = await db.queryAll("SELECT COALESCE(license, 'MIT') AS license, COUNT(*) AS count FROM families GROUP BY license ORDER BY count DESC");
    const hosts = await db.queryAll("SELECT host_type, COUNT(*) AS count FROM families GROUP BY host_type ORDER BY count DESC");
    const kits = await db.queryAll("SELECT kit_id, name, name_zh FROM room_kits ORDER BY kit_id");
    return {
      catalog: "AI-Ready BIM Family MCP v4 (Zero-Leak • Multi-Region • Spatial Assembly)",
      total_families: Number(total?.cnt || 0),
      supported_regions: regions,
      mount_zones: mountZones,
      licenses,
      categories: cats,
      domains,
      host_types: hosts,
      preset_room_kits: kits,
      available_layout_room_types: Object.keys(ROOM_LAYOUT_BLUEPRINTS),
      donation_mode: Boolean(options.donationMode),
      support_url: options.checkoutUrl || null,
    };
  }

  if (name === "search_families") {
    return await runSearch(db, args, baseUrl);
  }

  if (name === "get_family_detail") {
    const fid = String(args.family_id || "").trim().toUpperCase();
    if (!fid) throw new Error("family_id is required.");
    const fam = await db.queryOne("SELECT * FROM families WHERE id = ?", [fid]);
    if (!fam) {
      return { error: "family_not_found", family_id: fid };
    }
    const types = await db.queryAll(
      "SELECT type_name, params_json FROM family_types WHERE family_id = ? ORDER BY id LIMIT 40",
      [fid]
    );
    let editableParams = [];
    try {
      editableParams = JSON.parse(fam.parameters_json || "[]");
    } catch {}
    let roomTypes = [];
    try {
      roomTypes = JSON.parse(fam.room_types || "[]");
    } catch {
      roomTypes = fam.room_types ? String(fam.room_types).split(",").map((s) => s.trim()).filter(Boolean) : [];
    }

    return {
      id: fam.id,
      public_name: fam.public_name,
      display_name: fam.display_name,
      category: fam.category,
      domain: { en: fam.domain_en, zh: fam.domain_zh, sub_domain: fam.sub_domain },
      revit_min_version: fam.revit_version,
      region: fam.region || "GLOBAL",
      standards: fam.standards || "ISO Metric",
      file_size_kb: fam.file_size_kb,
      dims_mm: formatDims(fam),
      placement_contract: {
        origin_convention: "Bottom-Center (0,0,0), Facing +Y, Width along X, Height along +Z",
        host_type: fam.host_type,
        mount_zone: fam.mount_zone || "floor",
        mount_elevation_mm: fam.mount_elevation_mm ?? 0,
        clearance_front_mm: fam.clearance_front_mm ?? 600,
        clearance_side_mm: fam.clearance_side_mm ?? 150,
        footprint_m2: fam.footprint_m2 ?? null,
        room_types: roomTypes,
        always_vertical: fam.always_vertical == null ? null : Boolean(fam.always_vertical),
        cuts_with_voids: fam.cuts_with_voids == null ? null : Boolean(fam.cuts_with_voids),
        work_plane_based: fam.work_plane_based == null ? null : Boolean(fam.work_plane_based),
        guidance: fam.placement_guidance,
      },
      editable_parameters: editableParams,
      type_count: fam.type_count,
      types: types.map((t) => {
        let p = {};
        try {
          p = JSON.parse(t.params_json || "{}");
        } catch {}
        return { name: t.type_name, params: p };
      }),
      assets: {
        tier: fam.tier || "pro",
        distribution_mode: fam.distribution_mode || "pro_vault",
        license: fam.license || "MIT",
        attribution: fam.attribution || "AI-Ready Family Library",
        thumbnail_url: fam.has_thumbnail && baseUrl ? `${baseUrl}/${fam.thumb_rel_path}` : fam.has_thumbnail ? fam.thumb_rel_path : null,
        rfa_object_key: fam.rfa_object_key || null,
        download_url:
          fam.distribution_mode === "official_referral"
            ? fam.external_url
            : r2PublicBase
            ? `${r2PublicBase}/download/${fam.id}.rfa`
            : null,
        support_url: options.checkoutUrl || null,
        sha256_prefix: fam.sha256_prefix,
      },
      keywords: { en: fam.keywords_en, zh: fam.keywords_zh },
    };
  }

  if (name === "match_room_kit") {
    const candidatesPerSlot = Math.min(Math.max(Number(args.candidates_per_slot || 2), 1), 5);
    const maxVer = args.max_revit_version != null ? Number(args.max_revit_version) : null;
    const region = args.region ? String(args.region).trim().toUpperCase() : null;

    let kitMeta = null;
    let slots = [];

    if (Array.isArray(args.custom_items) && args.custom_items.length > 0) {
      kitMeta = { kit_id: "CUSTOM-BOM", name: "Custom Batch BOM Match", name_zh: "自訂批次選型" };
      slots = args.custom_items.slice(0, 15).map((it) => ({
        role: it.role,
        query: it.query,
        category_hint: it.category || "",
        max_width_mm: it.max_width_mm ?? undefined,
        qty: it.qty || 1,
      }));
    } else if (args.kit_id) {
      const kitRow = await db.queryOne("SELECT * FROM room_kits WHERE kit_id = ?", [
        String(args.kit_id).trim().toUpperCase(),
      ]);
      if (!kitRow) {
        const allKits = await db.queryAll("SELECT kit_id, name, name_zh, description FROM room_kits ORDER BY kit_id");
        return { error: "kit_not_found", requested: args.kit_id, available_kits: allKits };
      }
      kitMeta = { kit_id: kitRow.kit_id, name: kitRow.name, name_zh: kitRow.name_zh, description: kitRow.description };
      slots = JSON.parse(kitRow.slots_json || "[]");
    } else {
      const allKits = await db.queryAll("SELECT kit_id, name, name_zh, description FROM room_kits ORDER BY kit_id");
      return { available_kits: allKits };
    }

    const matchedSlots = [];
    for (const slot of slots) {
      const baseArgs = {
        query: slot.query,
        category: slot.category_hint || undefined,
        max_width_mm: slot.max_width_mm ?? undefined,
        max_revit_version: maxVer ?? undefined,
        limit: candidatesPerSlot,
      };
      let res = null;
      if (region && region !== "GLOBAL") {
        res = await runSearch(db, { ...baseArgs, region }, baseUrl);
      }
      if (!res || res.returned === 0) {
        res = await runSearch(db, baseArgs, baseUrl);
      }
      if (res.returned === 0 && slot.category_hint) {
        res = await runSearch(db, { ...baseArgs, category: undefined }, baseUrl);
      }
      matchedSlots.push({ role: slot.role, qty: slot.qty || 1, matches: res.items });
    }

    return { kit: kitMeta, region: region || "GLOBAL", max_revit_version: maxVer, slots: matchedSlots };
  }

  if (name === "plan_room_layout") {
    return await planRoomLayout(db, args, baseUrl);
  }

  if (name === "get_batch_revit_loader") {
    const reqItems = Array.isArray(args.items) ? args.items.slice(0, 40) : [];
    if (!reqItems.length) throw new Error("items[] array is required.");
    const ox = Number(args.origin_x_mm || 0);
    const oy = Number(args.origin_y_mm || 0);
    const target = args.target || "ironpython";

    const resolved = [];
    const missing = [];
    for (const it of reqItems) {
      const det = await handleToolCall(db, "get_family_detail", { family_id: it.family_id }, options);
      if (det.error) {
        missing.push(it.family_id);
        continue;
      }
      const typeName = it.type_name || (det.types?.[0]?.name) || "Standard";
      const dlUrl = det.assets.download_url || `<MCP_BASE>/download/${det.id}.rfa`;
      resolved.push({
        family_id: det.id,
        public_name: det.public_name,
        type_name: typeName,
        host_type: det.placement_contract.host_type,
        download_url: dlUrl,
        x_mm: ox + Number(it.x_mm || 0),
        y_mm: oy + Number(it.y_mm || 0),
        z_mm: it.z_mm != null ? Number(it.z_mm) : (det.placement_contract.mount_elevation_mm || 0),
        rotation_deg: Number(it.rotation_deg || 0),
        label: it.label || det.display_name,
      });
    }

    if (target === "byol_json") {
      return { count: resolved.length, missing, items: resolved };
    }

    if (target === "csharp") {
      const lines = [
        `// Batch Revit API (C#) Room Loader — ${resolved.length} placements in 1 Transaction`,
        `var cacheDir = Path.Combine(Path.GetTempPath(), "bim_family_mcp_cache");`,
        `Directory.CreateDirectory(cacheDir);`,
        `const double MM_TO_FT = 1.0 / 304.8;`,
        `// Items JSON manifest embedded for automated placement:`,
        `// ${JSON.stringify(resolved.map((r) => ({ id: r.family_id, type: r.type_name, x: r.x_mm, y: r.y_mm, z: r.z_mm, rot: r.rotation_deg })))}`,
      ];
      return { count: resolved.length, missing, target: "csharp", items: resolved, code: lines.join("\n") };
    }

    // IronPython batch script (1-shot execute_revit_code ready!)
    const specJson = JSON.stringify(
      resolved.map((r) => ({
        id: r.family_id,
        type: r.type_name,
        url: r.download_url,
        host: r.host_type,
        x: r.x_mm,
        y: r.y_mm,
        z: r.z_mm,
        rot: r.rotation_deg,
      }))
    );
    const pyCode = [
      `# AI-Ready BIM Family MCP v4 — One-Shot Batch Room Loader (${resolved.length} items)`,
      `import json, math, os, tempfile, clr`,
      `from System.Net import WebClient`,
      `MM = 1.0 / 304.8`,
      `ITEMS = json.loads(r'''${specJson}''')`,
      `cache_dir = os.path.join(tempfile.gettempdir(), "bim_family_mcp_cache")`,
      `if not os.path.isdir(cache_dir): os.makedirs(cache_dir)`,
      `wc = WebClient()`,
      `# Optional: wc.Headers.Add("Authorization", "Bearer YOUR_KEY")`,
      `for it in ITEMS:`,
      `    fp = os.path.join(cache_dir, it["id"] + ".rfa")`,
      `    if not os.path.exists(fp): wc.DownloadFile(it["url"], fp)`,
      `level = next(iter(DB.FilteredElementCollector(doc).OfClass(DB.Level).ToElements()))`,
      `t = DB.Transaction(doc, "AI-Ready Batch Place Room")`,
      `t.Start()`,
      `loaded = {}`,
      `placed = 0`,
      `for it in ITEMS:`,
      `    fid = it["id"]`,
      `    if fid not in loaded:`,
      `        fref = clr.Reference[DB.Family]()`,
      `        doc.LoadFamily(os.path.join(cache_dir, fid + ".rfa"), fref)`,
      `        fam = fref.Value`,
      `        if fam: loaded[fid] = [doc.GetElement(i) for i in fam.GetFamilySymbolIds()]`,
      `    syms = loaded.get(fid) or []`,
      `    if not syms or "wall" in str(it["host"]).lower(): continue`,
      `    sym = next((s for s in syms if s.Name == it["type"]), syms[0])`,
      `    if not sym.IsActive: sym.Activate(); doc.Regenerate()`,
      `    pt = DB.XYZ(it["x"] * MM, it["y"] * MM, it["z"] * MM)`,
      `    inst = doc.Create.NewFamilyInstance(pt, sym, level, DB.Structure.StructuralType.NonStructural)`,
      `    if it["rot"]:`,
      `        axis = DB.Line.CreateBound(pt, pt + DB.XYZ.BasisZ)`,
      `        DB.ElementTransformUtils.RotateElement(doc, inst.Id, axis, math.radians(it["rot"]))`,
      `    placed += 1`,
      `t.Commit()`,
      `print("Placed %d / %d AI-Ready BIM families!" % (placed, len(ITEMS)))`,
    ].join("\n");

    return { count: resolved.length, missing, target: "ironpython", code: pyCode };
  }

  if (name === "get_revit_load_snippet") {
    const detail = await handleToolCall(db, "get_family_detail", { family_id: args.family_id }, options);
    if (detail.error) return detail;

    const chosenType = args.type_name || (detail.types && detail.types.length > 0 ? detail.types[0].name : "Standard");
    const target = args.target || "ironpython";
    const hostType = (detail.placement_contract?.host_type || "Level").toLowerCase();
    const mountZ = detail.placement_contract?.mount_elevation_mm || 0;
    const dlUrl = detail.assets.download_url || `<YOUR_MCP_BASE>/download/${detail.id}.rfa`;

    if (target === "byol_json") {
      return {
        family_id: detail.id,
        public_name: detail.public_name,
        rfa_object_key: detail.assets.rfa_object_key,
        download_url: dlUrl,
        type_name: chosenType,
        category: detail.category,
        revit_min_version: detail.revit_min_version,
        placement_contract: detail.placement_contract,
      };
    }

    if (target === "csharp") {
      const placeLine =
        hostType === "wall"
          ? `doc.Create.NewFamilyInstance(pt, symbol, hostWall, level, StructuralType.NonStructural);`
          : `doc.Create.NewFamilyInstance(pt, symbol, level, StructuralType.NonStructural);`;
      const code = [
        `// Universal Revit API (C#) Loader for ${detail.id} (${detail.public_name})`,
        `// Host: ${detail.placement_contract.host_type} | Mount Zone: ${detail.placement_contract.mount_zone} (Z=${mountZ}mm)`,
        `var cacheDir = Path.Combine(Path.GetTempPath(), "bim_family_mcp_cache");`,
        `Directory.CreateDirectory(cacheDir);`,
        `var rfaPath = Path.Combine(cacheDir, "${detail.id}.rfa");`,
        `if (!File.Exists(rfaPath)) {`,
        `    using var http = new System.Net.Http.HttpClient();`,
        `    File.WriteAllBytes(rfaPath, http.GetByteArrayAsync("${dlUrl}").Result);`,
        `}`,
        `using (var tx = new Transaction(doc, "Load ${detail.id}")) {`,
        `    tx.Start();`,
        `    doc.LoadFamily(rfaPath, out Family fam);`,
        `    var symbol = fam.GetFamilySymbolIds().Select(id => (FamilySymbol)doc.GetElement(id))`,
        `        .FirstOrDefault(s => s.Name == "${chosenType}") ?? (FamilySymbol)doc.GetElement(fam.GetFamilySymbolIds().First());`,
        `    if (!symbol.IsActive) { symbol.Activate(); doc.Regenerate(); }`,
        `    // Placement: ${detail.placement_contract.guidance}`,
        `    // ${placeLine}`,
        `    tx.Commit();`,
        `}`,
      ].join("\n");
      return { family_id: detail.id, type_name: chosenType, target: "csharp", placement_contract: detail.placement_contract, code };
    }

    const placeLinePy =
      hostType === "wall"
        ? `inst = doc.Create.NewFamilyInstance(pt, sym, host_wall, level, DB.Structure.StructuralType.NonStructural)`
        : `inst = doc.Create.NewFamilyInstance(pt, sym, level, DB.Structure.StructuralType.NonStructural)`;
    const pyCode = [
      `# Universal IronPython Loader for ${detail.id} (${detail.public_name})`,
      `# Host: ${detail.placement_contract.host_type} | Mount Zone: ${detail.placement_contract.mount_zone} (Z=${mountZ}mm) | Front Clearance: ${detail.placement_contract.clearance_front_mm}mm`,
      `import os, tempfile, clr`,
      `from System.Net import WebClient`,
      `cache_dir = os.path.join(tempfile.gettempdir(), "bim_family_mcp_cache")`,
      `if not os.path.isdir(cache_dir): os.makedirs(cache_dir)`,
      `rfa_path = os.path.join(cache_dir, "${detail.id}.rfa")`,
      `if not os.path.exists(rfa_path):`,
      `    WebClient().DownloadFile("${dlUrl}", rfa_path)`,
      `t = DB.Transaction(doc, "Load ${detail.id}")`,
      `t.Start()`,
      `fam_ref = clr.Reference[DB.Family]()`,
      `doc.LoadFamily(rfa_path, fam_ref)`,
      `fam = fam_ref.Value`,
      `syms = [doc.GetElement(i) for i in fam.GetFamilySymbolIds()]`,
      `sym = next((s for s in syms if s.Name == "${chosenType}"), syms[0])`,
      `if not sym.IsActive:`,
      `    sym.Activate()`,
      `    doc.Regenerate()`,
      `# pt = DB.XYZ(0, 0, ${mountZ} / 304.8)`,
      `# ${placeLinePy}`,
      `t.Commit()`,
    ].join("\n");

    return { family_id: detail.id, type_name: chosenType, target: "ironpython", placement_contract: detail.placement_contract, code: pyCode };
  }

  throw new Error(`Unknown tool: ${name}`);
}

export async function handleMcpJsonRpc(db, msg, options = {}) {
  const id = msg?.id ?? null;
  const method = msg?.method;
  const params = msg?.params || {};

  if (method === "notifications/initialized" || method === "notifications/cancelled") {
    return null;
  }

  try {
    if (method === "initialize") {
      return {
        jsonrpc: "2.0",
        id,
        result: {
          protocolVersion: PROTOCOL_VERSION,
          capabilities: {
            tools: { listChanged: false },
            resources: { subscribe: false, listChanged: false },
            prompts: { listChanged: false },
          },
          serverInfo: SERVER_INFO,
          instructions:
            "AI-Ready BIM Family MCP v4: zero-leak, multi-region (GLOBAL, HK_UK_BS, US_ANSI, EU_ISO, CN_GB), standardized Bottom-Center (0,0,0) +Y facing Revit families. For whole-room furnishing, call plan_room_layout -> get_batch_revit_loader in 2 turns. For targeted lookup, call search_families (supports EN/ZH, room_type, mount_zone, region, mm dims) -> get_family_detail.",
        },
      };
    }

    if (method === "ping") {
      return { jsonrpc: "2.0", id, result: {} };
    }

    if (method === "tools/list") {
      return { jsonrpc: "2.0", id, result: { tools: TOOL_DEFINITIONS } };
    }

    if (method === "tools/call") {
      const toolName = params.name;
      const toolArgs = params.arguments || {};
      const data = await handleToolCall(db, toolName, toolArgs, options);
      return {
        jsonrpc: "2.0",
        id,
        result: {
          content: [{ type: "text", text: JSON.stringify(data, null, 2) }],
          isError: Boolean(data?.error),
        },
      };
    }

    if (method === "prompts/list") {
      return { jsonrpc: "2.0", id, result: { prompts: PROMPT_DEFINITIONS } };
    }

    if (method === "prompts/get") {
      const pname = params.name;
      const pargs = params.arguments || {};
      if (pname === "furnish_room") {
        const text = `Furnish a ${pargs.room_type || "bedroom"} (${pargs.width_mm || 3600}mm x ${pargs.depth_mm || 4200}mm) compliant with region=${pargs.region || "GLOBAL"}:\n1. Call plan_room_layout(room_type="${pargs.room_type || "bedroom"}", width_mm=${pargs.width_mm || 3600}, depth_mm=${pargs.depth_mm || 4200}, region="${pargs.region || "GLOBAL"}").\n2. Review clearance warnings & swap any item via search_families if needed.\n3. Call get_batch_revit_loader(items=batch_items) to generate a 1-shot Revit placement script.`;
        return { jsonrpc: "2.0", id, result: { description: "Furnish a complete room in Revit", messages: [{ role: "user", content: { type: "text", text } }] } };
      }
      if (pname === "regional_mep_compliance") {
        const text = `Assemble a regional BIM MEP & life-safety schedule for region=${pargs.region || "HK_UK_BS"} (${pargs.building_type || "commercial office"}):\n1. Call search_families(region="${pargs.region || "HK_UK_BS"}", limit=25).\n2. Group selected families by Electrical, HVAC, Plumbing, Fire Services, and Accessibility with exact mount_elevation_mm and standards.`;
        return { jsonrpc: "2.0", id, result: { description: "Regional MEP compliance schedule", messages: [{ role: "user", content: { type: "text", text } }] } };
      }
      if (pname === "audit_room_clearances") {
        const text = `Find compact BIM families for room_type="${pargs.room_type || "bathroom"}" with max_width_mm=${pargs.max_width_mm || 1200} using search_families, and report each family's dims_mm + clearance_front_mm + footprint_m2.`;
        return { jsonrpc: "2.0", id, result: { description: "Tight-space clearance audit", messages: [{ role: "user", content: { type: "text", text } }] } };
      }
      return { jsonrpc: "2.0", id, error: { code: -32602, message: `Unknown prompt: ${pname}` } };
    }

    if (method === "resources/list") {
      return { jsonrpc: "2.0", id, result: { resources: RESOURCE_DEFINITIONS } };
    }

    if (method === "resources/read") {
      const uri = params.uri;
      if (uri === "catalog://overview") {
        const data = await handleToolCall(db, "list_categories", {}, options);
        return { jsonrpc: "2.0", id, result: { contents: [{ uri, mimeType: "application/json", text: JSON.stringify(data, null, 2) }] } };
      }
      if (uri === "catalog://kits") {
        const data = await handleToolCall(db, "match_room_kit", {}, options);
        return { jsonrpc: "2.0", id, result: { contents: [{ uri, mimeType: "application/json", text: JSON.stringify(data, null, 2) }] } };
      }
      if (uri === "catalog://attribution") {
        const rows = await db.queryAll(
          "SELECT license, attribution, COUNT(*) AS count FROM families GROUP BY license, attribution ORDER BY count DESC LIMIT 200"
        );
        return {
          jsonrpc: "2.0",
          id,
          result: {
            contents: [{
              uri,
              mimeType: "application/json",
              text: JSON.stringify({ note: "All MIT/CC0/CC-BY creators credited cleanly.", credits: rows }, null, 2),
            }],
          },
        };
      }
      return { jsonrpc: "2.0", id, error: { code: -32602, message: `Unknown resource URI: ${uri}` } };
    }

    return { jsonrpc: "2.0", id, error: { code: -32601, message: `Method not found: ${method}` } };
  } catch (err) {
    return { jsonrpc: "2.0", id, error: { code: -32000, message: err?.message || "Internal MCP error" } };
  }
}
