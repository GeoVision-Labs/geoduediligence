"""Part 2 of the GeoDueDiligence Word documentation content module.

Covers Sections 4–6:
4. System Architecture & API Reference
5. Complete Technology Stack & Libraries Reference (Plain-English Explanations)
6. Results, Testing, Product Rating & Future Roadmap
"""

from __future__ import annotations

from typing import Any


def get_part2_sections() -> list[dict[str, Any]]:
    """Return structured documentation blocks for Sections 4 through 6."""
    return [
        _section_4_architecture_and_api(),
        _section_5_tech_stack_and_libraries(),
        _section_6_results_rating_and_roadmap(),
    ]


def _section_4_architecture_and_api() -> dict[str, Any]:
    return {
        "title": "4. System Architecture & API Reference",
        "blocks": [
            {
                "type": "paragraph",
                "text": (
                    "GeoDueDiligence is structured as a decoupled, API-first spatial due diligence "
                    "platform. A single-page web workstation communicates with a Python REST backend "
                    "over JSON, binary Mapbox Vector Tiles (.pbf), and downloadable PDF/CSV streams. "
                    "Every parcel check, document audit, and institutional underwriting decision flows "
                    "through deterministic backend services so results are reproducible and auditable."
                ),
            },
            {"type": "heading2", "text": "4.1 End-to-End Architecture Flow"},
            {
                "type": "bullets",
                "items": [
                    "Presentation Layer (React 18 + TypeScript + Leaflet): Renders the interactive VMRDA 2041 map, parcel search controls, Verdict-First Inspector, EC/Sale Deed PDF uploader, and B2B Underwriting & Batch CSV console. Map layers stream as lightweight vector tiles at zoom z14+ and click-to-inspect queries resolve directly to survey parcels.",
                    "API Gateway Layer (FastAPI): Exposes versioned REST endpoints under /api/v1 for parcel due diligence, document verification, report generation, and vector tiles, plus /api/v1/b2b for API-key-authenticated institutional underwriting and batch workflows.",
                    "Spatial Computation Engine (Shapely STRtree): Loads deduplicated VMRDA 2041 parcel polygons alongside zoning, 30 m water buffers, restricted/prohibited zones, road-widening corridors, railways, and administrative boundaries. Uses STRtree spatial indexing and UTM Zone 44N (EPSG:32644) projections for exact metric overlap and net buildable area calculations.",
                    "Document Verification Engine (PyMuPDF + RapidOCR): Extracts Village, Survey Number, Extent (Acres/Sq. Yds), LP Number, and Document Number from uploaded Form 15 Encumbrance Certificates and Sale Deeds. Uses native PDF text extraction first and automatically falls back to RapidOCR ONNX Runtime for scanned image PDFs.",
                    "Persistent Batch & Cache Store (SQLite): Persists B2B batch underwriting jobs, per-parcel results, and status transitions (PROCESSING to COMPLETED) in a local SQLite database so long-running portfolio jobs survive server restarts and support live polling and CSV export.",
                    "Dossier & Map Plate Generator (ReportLab + Matplotlib): Produces tamper-evident PDF due diligence dossiers containing a 300 DPI parcel map plate, Net Buildable Area breakdown, 4-pillar statutory findings, QR verification code, and provenance metadata.",
                ],
            },
            {
                "type": "callout",
                "title": "Architecture Summary",
                "text": (
                    "React 18 + TypeScript + Leaflet Frontend  ->  FastAPI REST API  ->  "
                    "Shapely STRtree Spatial Engine + SQLite Batch Store + "
                    "PyMuPDF / RapidOCR Document Verifier + ReportLab PDF Generator"
                ),
            },
            {"type": "heading2", "text": "4.2 Key REST API Endpoints"},
            {
                "type": "paragraph",
                "text": (
                    "The table below lists all primary endpoints exposed by the FastAPI backend. "
                    "B2B endpoints under /api/v1/b2b require an institutional API key header "
                    "(X-API-Key) and enforce organization-tier quotas."
                ),
            },
            {
                "type": "table",
                "headers": ["Method & Endpoint", "Category", "Input", "Output & Purpose"],
                "rows": [
                    [
                        "GET /api/v1/health",
                        "System",
                        "None",
                        "Returns service health status, engine readiness, and total indexed villages count.",
                    ],
                    [
                        "GET /api/v1/villages",
                        "Lookup",
                        "None",
                        "Returns the indexed list of VMRDA villages with mandal and district metadata for search dropdowns.",
                    ],
                    [
                        "POST /api/v1/verify",
                        "Due Diligence",
                        "JSON: village_name, survey_number, mandal, district",
                        "Runs 4-pillar spatial due diligence; returns Risk Grade (A–F), composite score, area_impact (gross vs. net buildable Sq. Yds), red flags, recommended_next_step, report_id, and report_hash.",
                    ],
                    [
                        "POST /api/v1/document/verify-pdf",
                        "Document Audit",
                        "Multipart PDF file + optional parcel context",
                        "Extracts EC / Sale Deed fields via PyMuPDF (with RapidOCR fallback) and returns extracted fields plus audit_result discrepancy checks.",
                    ],
                    [
                        "POST /api/v1/report/generate-pdf",
                        "Reporting",
                        "JSON due diligence payload / query",
                        "Generates and caches a 300 DPI ReportLab PDF dossier with QR code and returns its report_id and download metadata.",
                    ],
                    [
                        "GET /api/v1/report/download/{report_id}",
                        "Reporting",
                        "Path param: report_id",
                        "Streams the generated PDF dossier (application/pdf) starting with %PDF bytes.",
                    ],
                    [
                        "GET /api/v1/tiles/{layer}/{z}/{x}/{y}.pbf",
                        "Vector Tiles",
                        "Path params: layer, zoom z, tile x, y",
                        "Serves Mapbox Vector Tiles (.pbf) from PMTiles / spatial layers for high-speed Leaflet rendering.",
                    ],
                    [
                        "POST /api/v1/b2b/underwrite",
                        "B2B Underwriting",
                        "JSON: B2BUnderwritingRequest + X-API-Key",
                        "Evaluates a single mortgaged parcel; returns credit decision, max LTV, zone-adjusted valuation benchmark, and statutory covenants.",
                    ],
                    [
                        "POST /api/v1/b2b/batch-underwrite",
                        "B2B Batch",
                        "JSON: up to 500 parcel items + X-API-Key",
                        "Creates an async SQLite-backed batch job and returns BatchJobStatus (PROCESSING) for polling.",
                    ],
                    [
                        "POST /api/v1/b2b/batch-upload-csv",
                        "B2B Batch",
                        "Multipart CSV file + batch_title + X-API-Key",
                        "Parses a bulk loan portfolio CSV, enqueues background underwriting, and returns a trackable batch_id.",
                    ],
                    [
                        "GET /api/v1/b2b/batch-status/{batch_id}",
                        "B2B Batch",
                        "Path param: batch_id + X-API-Key",
                        "Polls SQLite job progress, processed/failed counts, and completed per-parcel underwriting summaries.",
                    ],
                    [
                        "GET /api/v1/b2b/batch-export/{batch_id}",
                        "B2B Batch",
                        "Path param: batch_id + X-API-Key",
                        "Exports all completed batch underwriting decisions, risk grades, and LTV metrics as a downloadable CSV.",
                    ],
                ],
            },
        ],
    }


def _section_5_tech_stack_and_libraries() -> dict[str, Any]:
    return {
        "title": "5. Complete Technology Stack & Libraries Reference (Plain-English Explanations)",
        "blocks": [
            {
                "type": "paragraph",
                "text": (
                    "Every library in GeoDueDiligence was chosen for reliability, deterministic "
                    "output, and compatibility with both geospatial processing and enterprise web "
                    "delivery. The tables below explain each backend Python package and frontend "
                    "JavaScript/TypeScript package in plain English."
                ),
            },
            {"type": "heading2", "text": "5.1 Backend Python Libraries"},
            {
                "type": "table",
                "headers": ["Library", "Version / Source", "Plain-English Purpose in GeoDueDiligence"],
                "rows": [
                    [
                        "fastapi",
                        ">=0.110.0 (requirements.txt)",
                        "Modern Python web framework that powers all REST API endpoints, validates inputs automatically, and generates interactive OpenAPI docs.",
                    ],
                    [
                        "uvicorn",
                        ">=0.28.0 (requirements.txt)",
                        "High-speed ASGI web server that runs the FastAPI backend and handles concurrent user and batch API requests.",
                    ],
                    [
                        "pydantic",
                        ">=2.6.0 (requirements.txt)",
                        "Defines strict data schemas (such as DueDiligenceQuery and B2BUnderwritingResponse) so malformed requests are caught immediately.",
                    ],
                    [
                        "reportlab",
                        ">=4.1.0 (requirements.txt)",
                        "Builds publication-grade multi-page PDF due diligence dossiers with tables, statutory badges, headers, and embedded map plates.",
                    ],
                    [
                        "PyMuPDF",
                        ">=1.24.0 (requirements.txt)",
                        "Reads text and renders page images from uploaded Encumbrance Certificates (ECs), Sale Deeds, and Master Plan PDFs.",
                    ],
                    [
                        "httpx",
                        ">=0.27.0 (requirements.txt)",
                        "Async-capable HTTP client used for outbound webhook delivery and internal service calls.",
                    ],
                    [
                        "requests",
                        ">=2.31.0 (requirements.txt)",
                        "Simple HTTP client used by data ingestion scripts and external API/webhook helpers.",
                    ],
                    [
                        "numpy",
                        ">=1.26.0 (requirements.txt)",
                        "Fast numerical array library supporting coordinate transforms, raster arrays, and image processing.",
                    ],
                    [
                        "Pillow",
                        ">=10.2.0 (requirements.txt)",
                        "Python imaging library used to crop, resize, and format map snapshots and PDF page images.",
                    ],
                    [
                        "rasterio",
                        ">=1.3.9 (requirements.txt)",
                        "Reads and georeferences raster GIS imagery (GeoTIFFs) during Master Plan sheet alignment.",
                    ],
                    [
                        "opencv-python",
                        ">=4.9.0 (requirements.txt)",
                        "Computer-vision toolkit used in GIS sheet preprocessing, line/contour detection, and image enhancement before OCR.",
                    ],
                    [
                        "python-multipart",
                        ">=0.0.9 (requirements.txt)",
                        "Enables FastAPI to accept multipart/form-data file uploads for PDF documents and batch CSV portfolios.",
                    ],
                    [
                        "sqlalchemy",
                        ">=2.0.0 (requirements.txt)",
                        "Python SQL toolkit and ORM layer ready for structured database access and future PostgreSQL/PostGIS migration.",
                    ],
                    [
                        "psycopg2-binary",
                        ">=2.9.9 (requirements.txt)",
                        "PostgreSQL database driver included to support seamless connection to PostGIS in production deployments.",
                    ],
                    [
                        "shapely",
                        ">=2.0.0 (requirements.txt)",
                        "Core geometry engine used for polygon intersections, 30 m buffer calculations, STRtree spatial indexing, and net buildable area math.",
                    ],
                    [
                        "pmtiles",
                        ">=0.3.0 (requirements.txt)",
                        "Reads cloud-optimized PMTiles archives so hundreds of thousands of parcels can be served via byte-range requests without a heavy tile server.",
                    ],
                    [
                        "mapbox_vector_tile",
                        ">=2.0.1 (requirements.txt)",
                        "Encodes and decodes Mapbox Vector Tile (.pbf) payloads for crisp, zoom-adaptive map rendering in the browser.",
                    ],
                    [
                        "matplotlib",
                        ">=3.8.0 (requirements.txt)",
                        "Renders high-resolution (300 DPI) parcel boundary and hazard-overlap map plates embedded into PDF reports.",
                    ],
                    [
                        "rapidocr_onnxruntime",
                        "Optional / OCR runtime",
                        "Lightweight offline OCR engine (ONNX Runtime) used as an automatic fallback when an uploaded EC or Sale Deed PDF is a scanned image without selectable text.",
                    ],
                    [
                        "sqlite3",
                        "Python Standard Library",
                        "Zero-configuration embedded relational database powering persistent B2B batch job queues and status tracking.",
                    ],
                    [
                        "python-docx",
                        "Documentation tooling",
                        "Programmatically generates styled Microsoft Word (.docx) technical and stakeholder documentation.",
                    ],
                    [
                        "pytest",
                        "Test runner",
                        "Runs automated backend regression tests covering health, parcel verification, PDF audit, report generation, SQLite batch persistence, and underwriting.",
                    ],
                ],
            },
            {"type": "heading2", "text": "5.2 Frontend JavaScript & TypeScript Libraries"},
            {
                "type": "table",
                "headers": ["Package", "Version (package.json)", "Role", "Plain-English Purpose in GeoDueDiligence"],
                "rows": [
                    [
                        "react",
                        "^18.3.1",
                        "Dependency",
                        "Core UI library powering the interactive workstation components, state management, and tab workflows.",
                    ],
                    [
                        "react-dom",
                        "^18.3.1",
                        "Dependency",
                        "Renders the React component tree into the browser DOM.",
                    ],
                    [
                        "leaflet",
                        "^1.9.4",
                        "Dependency",
                        "Interactive web mapping library displaying VMRDA parcel boundaries, zoning overlays, water/road buffers, and click-to-inspect popups.",
                    ],
                    [
                        "lucide-react",
                        "^0.460.0",
                        "Dependency",
                        "Clean, consistent vector icon set used across risk badges, navigation tabs, uploaders, and action buttons.",
                    ],
                    [
                        "clsx",
                        "^2.1.1",
                        "Dependency",
                        "Tiny utility for conditionally joining CSS class names based on component state (e.g., risk grade colors).",
                    ],
                    [
                        "tailwind-merge",
                        "^2.5.4",
                        "Dependency",
                        "Safely merges Tailwind CSS utility classes without style conflicts in reusable UI components.",
                    ],
                    [
                        "typescript",
                        "^5.6.3",
                        "DevDependency",
                        "Adds static type checking across all frontend API models and components, catching data mismatches at compile time.",
                    ],
                    [
                        "vite",
                        "^5.4.11",
                        "DevDependency",
                        "Ultra-fast frontend build tool and dev server that bundles the React/TypeScript app into optimized production assets.",
                    ],
                    [
                        "@vitejs/plugin-react",
                        "^4.3.3",
                        "DevDependency",
                        "Enables Fast Refresh and JSX transformation for React inside Vite.",
                    ],
                    [
                        "tailwindcss",
                        "^3.4.15",
                        "DevDependency",
                        "Utility-first CSS framework used to style the split-pane workstation, verdict cards, and tables.",
                    ],
                    [
                        "autoprefixer",
                        "^10.4.20",
                        "DevDependency",
                        "Automatically adds vendor CSS prefixes so layouts render consistently across Chrome, Edge, Firefox, and Safari.",
                    ],
                    [
                        "postcss",
                        "^8.4.49",
                        "DevDependency",
                        "CSS transformation pipeline required by Tailwind CSS and Autoprefixer during builds.",
                    ],
                    [
                        "@types/react, @types/react-dom, @types/leaflet, @types/node",
                        "^18.3.12 / ^18.3.12 / ^1.9.14 / ^22.9.0",
                        "DevDependencies",
                        "TypeScript type definitions for React, Leaflet, and Node tooling so editors and tsc --noEmit validate every API call.",
                    ],
                ],
            },
        ],
    }


def _section_6_results_rating_and_roadmap() -> dict[str, Any]:
    return {
        "title": "6. Results, Testing, Product Rating & Future Roadmap",
        "blocks": [
            {"type": "heading2", "text": "6.1 Verified Test & Build Results"},
            {
                "type": "paragraph",
                "text": (
                    "All core backend workflows and frontend production builds were verified "
                    "against the live repository prior to release:"
                ),
            },
            {
                "type": "table",
                "headers": ["Check Suite", "Command Executed", "Verified Result", "Scope Covered"],
                "rows": [
                    [
                        "Backend API & Service Regression Suite",
                        "pytest tests/test_api_regression.py -v",
                        "8 passed, 0 failed (44.84s)",
                        "Health check, village index, Kagitha Sy. 69 verification (area_impact & hash), restricted/buffer risk flagging (Nakkapalle Sy. 8), PyMuPDF Form 15 EC extraction, %PDF report generation, SQLite BatchProcessor persistence & CSV export, and R-1 vs. AG-1 valuation benchmarks.",
                    ],
                    [
                        "Frontend TypeScript Check",
                        "npx tsc --noEmit",
                        "0 errors",
                        "Full static type verification across all React components, Leaflet map layers, and B2B/B2C API response types.",
                    ],
                    [
                        "Frontend Production Bundle",
                        "npm run build",
                        "Succeeded in 8.02s (1,583 modules transformed)",
                        "Produced optimized production assets (dist/index.html, CSS, and JS bundles) with zero build errors.",
                    ],
                ],
            },
            {"type": "heading2", "text": "6.2 Honest Product Evaluation"},
            {
                "type": "callout",
                "title": "Overall Product Scores",
                "text": (
                    "Novelty & Market Fit: 8.5 / 10  |  Industry Readiness: 7.5 / 10"
                ),
            },
            {
                "type": "bullets",
                "items": [
                    "Key Strengths (Why 8.5/10 Novelty & Market Fit): Unifies 155,354 deduplicated VMRDA 2041 parcels with 7 regional constraint layers in a single workstation; replaces manual Master Plan PDF eyeballing with exact UTM metric net-buildable-area math; bridges retail buyer due diligence and institutional bank batch underwriting via one deterministic engine.",
                    "Key Strengths (Technical Execution): Fast Shapely STRtree spatial indexing, offline-capable RapidOCR fallback for scanned EC/Sale Deed PDFs, SQLite-backed async batch job persistence, and 300 DPI ReportLab PDF dossiers with QR verification.",
                    "Remaining Production Gaps (Why 7.5/10 Industry Readiness): Survey numbers on raster-scanned Master Plan sheets P2, P3, and P5 still require OCR label extraction for 100% parcel-level completeness; MeeBhoomi/IGRS/SRO checks currently rely on uploaded PDFs or local rules rather than live government API feeds; single-node SQLite and static API-key config should be upgraded to PostgreSQL/PostGIS and database-backed org auth for multi-tenant enterprise scale.",
                ],
            },
            {"type": "heading2", "text": "6.3 Future Roadmap"},
            {
                "type": "table",
                "headers": ["Horizon", "Initiative", "Business & Technical Impact"],
                "rows": [
                    [
                        "Phase 1 (Near-Term)",
                        "Complete Survey Number OCR on Sheets P2, P3, and P5",
                        "Closes the remaining raster-sheet survey label gap so every VMRDA sheet matches the text-native completeness of P4 and P6.",
                    ],
                    [
                        "Phase 2 (Scale-Up)",
                        "PostGIS + pg_tileserv Migration",
                        "Replaces in-memory GeoJSON/SQLite storage with spatially indexed PostgreSQL/PostGIS tables and dynamic pg_tileserv vector tiles for horizontal scaling across Andhra Pradesh.",
                    ],
                    [
                        "Phase 3 (Live Data)",
                        "Live MeeBhoomi, IGRS & SRO Integrations",
                        "Connects directly to state land-record and registration portals for real-time Adangal, 1-B, Section 22A, and Encumbrance Certificate verification.",
                    ],
                    [
                        "Phase 4 (Enterprise)",
                        "Database-Backed Org Auth, RBAC & Audit Logs",
                        "Adds role-based access control, self-serve API key rotation, rate-limit metering, and immutable compliance audit trails for banks and NBFCs.",
                    ],
                ],
            },
        ],
    }
