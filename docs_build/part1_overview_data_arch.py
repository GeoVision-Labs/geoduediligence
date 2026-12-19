"""Part 1 of the GeoDueDiligence documentation content:
1. Executive Summary & Problem Statement
2. Full Product Walkthrough (Every User Workflow)
3. Datasets & Geospatial Engineering
"""

from __future__ import annotations

from typing import Any


def get_part1_sections() -> list[dict[str, Any]]:
    """Return structured documentation sections for Part 1."""
    return [
        _section_executive_summary(),
        _section_product_walkthrough(),
        _section_datasets_and_geospatial(),
    ]


def _section_executive_summary() -> dict[str, Any]:
    return {
        "title": "1. Executive Summary & Problem Statement",
        "blocks": [
            {
                "type": "paragraph",
                "text": (
                    "GeoDueDiligence is a B2B land intelligence and spatial due diligence workstation "
                    "built for the Visakhapatnam Metropolitan Region Development Authority (VMRDA) "
                    "Master Plan 2041 jurisdiction. Covering 7,328 km² of notified territory across "
                    "Visakhapatnam, Anakapalli, and Vizianagaram districts (within a 12,827.23 km² "
                    "gross regional extent), it replaces days of fragmented manual checks with a "
                    "single, auditable parcel review workflow."
                ),
            },
            {
                "type": "heading2",
                "text": "Why Land Due Diligence in VMRDA Was Slow and Error-Prone",
            },
            {
                "type": "paragraph",
                "text": (
                    "Before GeoDueDiligence, banks, housing finance companies, legal reviewers, and "
                    "developers had to piece together land status from disconnected portals and static "
                    "documents. Four structural bottlenecks routinely delayed credit underwriting and "
                    "created hidden legal or construction risks:"
                ),
            },
            {
                "type": "bullets",
                "items": [
                    (
                        "Static Master Plan PDFs: The VMRDA Master Plan 2041 spans six large map "
                        "sheets across 7,328 km². Determining whether a specific survey number sits "
                        "in a residential, commercial, industrial, agricultural, or eco-sensitive "
                        "zone required manual visual inspection of multi-gigabyte PDF plates without "
                        "exact boundary math."
                    ),
                    (
                        "Disconnected MeeBhoomi and Section 22A Checks: Land ownership, classification "
                        "(Rayituwari Patta vs. D-Form/assigned land), and statutory Section 22A "
                        "prohibitions live on separate state revenue portals. Missing a prohibited "
                        "or protected parcel flag exposes lenders and buyers to non-alienable title."
                    ),
                    (
                        "Unauthorized Layouts: Speculative plots frequently fall inside unapproved "
                        "layouts notified by the VMRDA Enforcement Wing under the APMR&UDA Act 2016, "
                        "triggering building plan freezes, utility denials, or demolition notices."
                    ),
                    (
                        "Hidden Water Buffers and Road Widening Corridors: Static maps rarely "
                        "quantify how much of a parcel is consumed by a mandatory 30-meter "
                        "waterbody buffer, a 9-meter no-development zone, a Coastal Regulation Zone "
                        "(CRZ), or a proposed Master Plan road widening reservation—leaving "
                        "buyers unaware of their true net buildable area."
                    ),
                ],
            },
            {
                "type": "heading2",
                "text": "How GeoDueDiligence Solves This in One Workstation",
            },
            {
                "type": "paragraph",
                "text": (
                    "GeoDueDiligence unifies cadastral parcel boundaries, Master Plan 2041 zoning, "
                    "environmental setbacks, road widening corridors, layout approvals, and title "
                    "screening into one interactive workstation and B2B API. When a user selects a "
                    "parcel—by District, Mandal, Village, and Survey Number, or by clicking directly "
                    "on the map—the platform runs a multi-layer spatial and regulatory audit in "
                    "seconds."
                ),
            },
            {
                "type": "table",
                "headers": ["Stakeholder", "Traditional Bottleneck", "GeoDueDiligence Outcome"],
                "rows": [
                    [
                        "Banks & HFCs",
                        "Manual collateral checks and inconsistent LTV estimates",
                        "Composite Risk Grade (A+ to F), Net Buildable Area, and corridor-benchmarked valuation",
                    ],
                    [
                        "Legal Reviewers",
                        "Cross-reading Form 15 ECs, Sale Deeds, and 22A lists by hand",
                        "Automated PDF text/OCR extraction with instant discrepancy detection",
                    ],
                    [
                        "Developers & Buyers",
                        "Surprises from 30m water buffers or road widening after purchase",
                        "Exact Sq. Yds overlap breakdown before committing capital",
                    ],
                    [
                        "Engineering & Risk Teams",
                        "No repeatable audit trail or batch portfolio screening",
                        "Persistent SQLite batch job queue, API key auth, and 300 DPI PDF dossiers",
                    ],
                ],
            },
            {
                "type": "callout",
                "title": "Single Source of Truth",
                "text": (
                    "Every parcel review produces an institutional scorecard, exact metric "
                    "overlap areas, statutory citations, data provenance metadata, and an "
                    "exportable 5-page PDF dossier stamped with a unique report ID and QR code."
                ),
            },
        ],
    }


def _section_product_walkthrough() -> dict[str, Any]:
    return {
        "title": "2. Full Product Walkthrough (Every User Workflow)",
        "blocks": [
            {
                "type": "paragraph",
                "text": (
                    "The GeoDueDiligence workstation is organized around six end-to-end workflows "
                    "designed so both non-technical reviewers (bankers, legal counsel) and technical "
                    "analysts can move from parcel discovery to final underwriting sign-off without "
                    "leaving the browser."
                ),
            },
            {
                "type": "heading2",
                "text": "2.1 Parcel & Planning Review (Search + Interactive Map at z14+)",
            },
            {
                "type": "paragraph",
                "text": (
                    "Users begin in the top Omnibar or directly on the interactive GIS map. The "
                    "Omnibar dynamically populates District and Mandal filters from the indexed "
                    "VMRDA village catalog, followed by Village selection and Survey Number input "
                    "(with quick-load Sample Parcels for demonstrations and benchmarking). "
                    "Alternatively, users can pan and zoom the Leaflet map across the VMRDA region; "
                    "once zoomed to level 14 or higher (z14+), individual cadastral parcel "
                    "boundaries render as crisp vector tiles, allowing one-click parcel selection "
                    "and immediate review."
                ),
            },
            {
                "type": "heading2",
                "text": "2.2 Verdict-First Inspector (Grade A+–F, Score 0–100 & 4-Pillar Evidence)",
            },
            {
                "type": "paragraph",
                "text": (
                    "Review results open in the right-hand Verdict-First Inspector. Rather than "
                    "forcing users to interpret raw GIS attributes, the top summary displays the "
                    "headline Risk Grade (A+ through F), the numerical Composite Risk Score (0–100, "
                    "where lower scores indicate lower risk), and a plain-English Recommended Next "
                    "Step tailored to the highest-severity finding."
                ),
            },
            {
                "type": "table",
                "headers": ["Grade", "Score Range", "Decision Posture"],
                "rows": [
                    ["A+", "0 – 18", "Safe to Acquire / Prime Asset"],
                    ["A", "19 – 32", "Low Risk / Proceed with Standard Due Diligence"],
                    ["B", "33 – 48", "Moderate Risk / Conditional Acquisition"],
                    ["C", "49 – 65", "Elevated Risk / Legal Remediation Required"],
                    ["D", "66 – 80", "High Risk / Transaction Discouraged"],
                    ["F", "81 – 100", "Critical Risk / Do Not Proceed (Prohibited)"],
                ],
            },
            {
                "type": "paragraph",
                "text": (
                    "Beneath the verdict, the Inspector weights four regulatory pillars—Title & "
                    "Section 22A (35%), Master Plan Zoning (30%), Layout Legitimacy (20%), and "
                    "Flood, Water Buffer & CRZ (15%)—into structured Evidence Cards. Each card lists "
                    "applicable statutory citations, data provenance (live portal query, cached "
                    "snapshot, baseline dataset extract, or unverified), and a 'View on map' action "
                    "that toggles and pans the map directly to the relevant constraint layer."
                ),
            },
            {
                "type": "heading2",
                "text": "2.3 Exact Overlap & Net Buildable Area Calculator",
            },
            {
                "type": "paragraph",
                "text": (
                    "For polygon parcels, the spatial engine calculates exact constraint overlaps in "
                    "square yards and acres rather than relying on simple yes/no flags. In the "
                    "Summary & Findings view, the Net Buildable Area card breaks down:"
                ),
            },
            {
                "type": "bullets",
                "items": [
                    "Gross Parcel Area (Sq. Yds): Total cadastral polygon area before deductions.",
                    (
                        "Constraint Overlap Breakdown (Sq. Yds): Separate measurements for Road "
                        "Widening Corridors, 30m Waterbody Buffers, and Restricted/Protected Zones, "
                        "combined via geometric union so overlapping constraints are never "
                        "double-counted."
                    ),
                    (
                        "Net Buildable Area (Sq. Yds, Acres & %): Remaining developable land area "
                        "and percentage of gross extent available for construction and collateral "
                        "valuation."
                    ),
                ],
            },
            {
                "type": "heading2",
                "text": "2.4 EC & Sale Deed PDF Cross-Verification",
            },
            {
                "type": "paragraph",
                "text": (
                    "Legal reviewers can upload an Encumbrance Certificate (Form 15), Sale Deed, "
                    "or Revenue Record (1B/Adangal) PDF directly inside the workstation. The "
                    "document verifier first extracts embedded text using PyMuPDF (fitz). If the "
                    "uploaded file is a scanned image PDF with insufficient embedded text, it "
                    "automatically falls back to RapidOCR (rendered at 150 DPI). The parser "
                    "extracts Village, Mandal, District, Survey Number, Extent (Acres, Sq. Yds, "
                    "or Cents), Layout Permission (LP) Number, and Document/Registration Number, "
                    "then runs a live spatial audit on the extracted parcel and highlights any "
                    "discrepancies between the paper document and official GIS records."
                ),
            },
            {
                "type": "heading2",
                "text": "2.5 Village/Zone Underwriting Calculator & Async Batch CSV Processing",
            },
            {
                "type": "paragraph",
                "text": (
                    "Credit teams can model collateral value in the Underwriting tab or screen "
                    "entire portfolios via Batch Processing:"
                ),
            },
            {
                "type": "bullets",
                "items": [
                    (
                        "Village & Zone Underwriting Calculator: Automatically pre-fills land "
                        "area using Net Buildable Sq. Yds (when available, or gross extent) and "
                        "applies an indicative village/corridor benchmark rate adjusted by Master "
                        "Plan zone multipliers (e.g., C-1 Commercial 1.30x, MUZ Mixed Use 1.15x, "
                        "R-1 Residential 1.00x, AG-1 Agricultural 0.65x, GZ-1 Green Zone 0.25x)."
                    ),
                    (
                        "Async Batch CSV Processing: Authenticated B2B clients (via X-API-Key "
                        "header) can upload multi-parcel CSV files or trigger sample underwriting "
                        "batches. Jobs are queued in a thread-safe SQLite database "
                        "(data/batch_jobs.db) and processed asynchronously in the background. The "
                        "UI polls job status every 750ms to render a live progress bar "
                        "(processed_records / total_records), and completed batches can be "
                        "exported as CSV or delivered via HMAC-SHA256 signed webhooks."
                    ),
                ],
            },
            {
                "type": "heading2",
                "text": "2.6 Publication-Grade PDF Dossier",
            },
            {
                "type": "paragraph",
                "text": (
                    "With one click, any parcel review can be downloaded as an institutional "
                    "5-page PDF Dossier. Page 1 presents the executive verdict, Recommended Next "
                    "Step, Net Buildable Area breakdown table, and Data Source & Provenance table. "
                    "Subsequent pages include a 300 DPI OpenStreetMap cartographic plate with "
                    "strategic landmark pinpoints, scale bar, clean legend, statutory pillar "
                    "findings, pre-disbursement legal covenants, and a verification QR code."
                ),
            },
        ],
    }


def _section_datasets_and_geospatial() -> dict[str, Any]:
    return {
        "title": "3. Datasets & Geospatial Engineering",
        "blocks": [
            {
                "type": "paragraph",
                "text": (
                    "GeoDueDiligence is backed by a verified, deduplicated geospatial dataset "
                    "extracted from all six sheets of the VMRDA Master Plan 2041 (P1 through P6). "
                    "The sections below document the exact parcel counts, regional vector layers, "
                    "coordinate reference systems, and tile-serving architecture."
                ),
            },
            {
                "type": "heading2",
                "text": "3.1 VMRDA Master Plan 2041 Six-Sheet Coverage & Parcel Counts",
            },
            {
                "type": "paragraph",
                "text": (
                    "The regional cadastral index contains exactly 155,354 deduplicated parcel "
                    "polygons across six Master Plan sheets. Depending on how each official VMRDA "
                    "sheet PDF was published, parcel labels and boundaries were extracted using "
                    "either OCR-assisted vectorization (sheets p1, p2, p3, and p5) or native PDF "
                    "text extraction (sheets p4 and p6)."
                ),
            },
            {
                "type": "table",
                "headers": [
                    "Sheet",
                    "Extraction Method",
                    "Deduplicated Parcels",
                    "GeoJSON Size (MB)",
                    "Primary Corridors Covered",
                ],
                "rows": [
                    [
                        "p1",
                        "OCR",
                        "14,367",
                        "32.46",
                        "South-West Anakapalli (Payakaraopeta, Nakkapalli, S. Rayavaram, Yelamanchili)",
                    ],
                    [
                        "p2",
                        "OCR",
                        "32,914",
                        "166.86",
                        "South-Central Anakapalli (Atchutapuram SEZ, Paravada, Kasimkota, Rambilli)",
                    ],
                    [
                        "p3",
                        "OCR",
                        "30,521",
                        "103.02",
                        "Central Visakhapatnam (Urban Core, Gajuwaka, Pedagantyada, Sabbavaram, Pendurthi)",
                    ],
                    [
                        "p4",
                        "PDF Text",
                        "56,564",
                        "118.62",
                        "North-East Visakhapatnam & Vizianagaram (Bhogapuram Airport, Tarluvada, Bheemunipatnam)",
                    ],
                    [
                        "p5",
                        "OCR",
                        "14,220",
                        "64.35",
                        "North-West Vizianagaram (Kothavalasa, Vepada, Lakkavarapukota, Jami, S.Kota)",
                    ],
                    [
                        "p6",
                        "PDF Text",
                        "6,768",
                        "27.31",
                        "North Vizianagaram (Vizianagaram MC, Denkada, Nellimarla, Gurla, Garividi, Pusapatirega)",
                    ],
                    [
                        "Total (P1–P6)",
                        "4 OCR / 2 PDF Text",
                        "155,354",
                        "512.62",
                        "100% VMRDA Master Plan 2041 Jurisdiction (7,328 km²)",
                    ],
                ],
            },
            {
                "type": "heading2",
                "text": "3.2 Regional Vector Layers (VMRDA Manifest)",
            },
            {
                "type": "paragraph",
                "text": (
                    "Alongside the 155,354 cadastral parcels, seven regional vector layers are "
                    "loaded into Shapely STRtree spatial indexes for sub-second intersection and "
                    "proximity queries:"
                ),
            },
            {
                "type": "table",
                "headers": ["Layer File", "Feature Count", "Size (MB)", "Regulatory & Analytical Purpose"],
                "rows": [
                    [
                        "vmrda_zoning_all.geojson",
                        "77",
                        "81.96",
                        "Master Plan 2041 land-use zoning polygons (Residential, Commercial, Industrial, Green, etc.)",
                    ],
                    [
                        "vmrda_water_buffers_all.geojson",
                        "30",
                        "62.08",
                        "Waterbodies and statutory 9m / 30m environmental setback buffers",
                    ],
                    [
                        "vmrda_restricted_all.geojson",
                        "35",
                        "19.64",
                        "Statutory protected, forest, hill, and non-alienable restriction zones",
                    ],
                    [
                        "vmrda_roads_all.geojson",
                        "6,398",
                        "2.82",
                        "Regional arterial, highway, and Master Plan road network centerlines",
                    ],
                    [
                        "vmrda_road_buffers_all.geojson",
                        "72",
                        "2.40",
                        "Proposed road widening corridors used to compute exact buildable area deductions",
                    ],
                    [
                        "vmrda_railways_all.geojson",
                        "334",
                        "0.15",
                        "Railway corridors for proximity and setback screening",
                    ],
                    [
                        "vmrda_admin_boundaries_all.geojson",
                        "26,752",
                        "8.75",
                        "District, mandal, and revenue village administrative boundaries",
                    ],
                ],
            },
            {
                "type": "heading2",
                "text": "3.3 Coordinate Reference Systems & Vector Tile Serving (MVT / PMTiles)",
            },
            {
                "type": "paragraph",
                "text": (
                    "Geospatial accuracy requires separating web map display coordinates from "
                    "metric engineering calculations. GeoDueDiligence enforces a strict dual-CRS "
                    "pipeline:"
                ),
            },
            {
                "type": "bullets",
                "items": [
                    (
                        "EPSG:4326 (WGS 84) for Web Storage & Vector Tiles: All GeoJSON layers, "
                        "parcel centroids, and Leaflet map overlays are stored and served in "
                        "standard geographic latitude/longitude (EPSG:4326) so they align "
                        "seamlessly with OpenStreetMap, satellite basemaps, and 300 DPI PDF map "
                        "plates."
                    ),
                    (
                        "EPSG:32644 (WGS 84 / UTM Zone 44N) for Metric Math: Whenever the spatial "
                        "engine measures parcel area, road-widening overlap, 30m waterbody buffer "
                        "distance, or net buildable square yards, geometries are projected on the "
                        "fly from EPSG:4326 to EPSG:32644 via pyproj. Because UTM Zone 44N operates "
                        "in true meters across coastal Andhra Pradesh, area and buffer calculations "
                        "avoid angular distortion."
                    ),
                    (
                        "MVT & PMTiles v3 Vector Tile Serving: To render 155,354+ parcels and "
                        "regional overlays smoothly in the browser without shipping 500+ MB of raw "
                        "GeoJSON, the backend serves dynamic Mapbox Vector Tiles (.pbf / .mvt) "
                        "backed by an in-memory LRU tile cache, alongside a static PMTiles v3 "
                        "archive (vmrda_parcels.pmtiles) supporting HTTP Range requests."
                    ),
                ],
            },
            {
                "type": "callout",
                "title": "Why Dual-CRS Matters for Underwriting",
                "text": (
                    "Computing buffer distances or polygon intersections in degrees (EPSG:4326) "
                    "introduces East-West distortion. Projecting every query into EPSG:32644 "
                    "ensures that a 30m water setback or a 500 Sq. Yds road-widening deduction "
                    "matches survey-grade metric ground truth."
                ),
            },
        ],
    }
