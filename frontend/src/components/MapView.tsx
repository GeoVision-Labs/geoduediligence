import React, { useEffect, useRef, useState } from 'react';
import { Layers, Globe, Map as MapIcon, Mountain, Eye, Check } from 'lucide-react';
import { BasemapMode, AuditResult } from '../types';

declare const L: any;

interface MapViewProps {
  auditResult: AuditResult | null;
  selectedVillage: string;
  onSelectParcel: (village: string, survey: string) => void;
}

export const MapView: React.FC<MapViewProps> = ({
  auditResult,
  selectedVillage,
  onSelectParcel,
}) => {
  const mapContainerRef = useRef<HTMLDivElement>(null);
  const mapInstanceRef = useRef<any>(null);
  const baseLayersRef = useRef<Record<string, any>>({});
  const activeOverlayLayersRef = useRef<Record<string, any>>({});
  const vectorGridRef = useRef<any>(null);
  const highlightLayerRef = useRef<any>(null);

  const [currentBasemap, setCurrentBasemap] = useState<BasemapMode>('street');
  const [currentZoom, setCurrentZoom] = useState<number>(13);
  const [showBasemapMenu, setShowBasemapMenu] = useState(false);
  const [showLayerMenu, setShowLayerMenu] = useState(false);

  // Layer Visibility Toggles
  const [layers, setLayers] = useState({
    cadastral: true,
    zoning: true,
    prohibited: true,
    waterbody: true,
  });

  useEffect(() => {
    const L = (window as any).L;
    if (!mapContainerRef.current || mapInstanceRef.current || !L) return;

    // Initialize Leaflet Map centered on VMRDA Anandapuram / Tarluvada Corridor
    const map = L.map(mapContainerRef.current, {
      center: [17.892, 83.376],
      zoom: 13,
      zoomControl: false,
    });
    mapInstanceRef.current = map;

    // Zoom Controls at Top Right
    L.control.zoom({ position: 'topright' }).addTo(map);

    // Track Zoom Level
    map.on('zoomend', () => {
      setCurrentZoom(map.getZoom());
    });

    // 1. Enterprise Basemaps (Unmetered, Zero Watermarks)
    const esriStreet = L.tileLayer(
      'https://server.arcgisonline.com/ArcGIS/rest/services/World_Street_Map/MapServer/tile/{z}/{y}/{x}',
      { maxZoom: 19, attribution: '© Esri' }
    );

    const esriImagery = L.layerGroup([
      L.tileLayer(
        'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
        { maxZoom: 19, attribution: '© Esri World Imagery' }
      ),
      L.tileLayer(
        'https://server.arcgisonline.com/ArcGIS/rest/services/Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}',
        { maxZoom: 19 }
      ),
    ]);

    const osmStandard = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
      maxZoom: 19,
      attribution: '© OpenStreetMap contributors',
    });

    const esriTopo = L.tileLayer(
      'https://server.arcgisonline.com/ArcGIS/rest/services/World_Topo_Map/MapServer/tile/{z}/{y}/{x}',
      { maxZoom: 19, attribution: '© Esri Topo' }
    );

    const esriCanvas = L.layerGroup([
      L.tileLayer(
        'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Base/MapServer/tile/{z}/{y}/{x}',
        { maxZoom: 16, attribution: '© Esri Dark Canvas' }
      ),
      L.tileLayer(
        'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Dark_Gray_Reference/MapServer/tile/{z}/{y}/{x}',
        { maxZoom: 16 }
      ),
    ]);

    baseLayersRef.current = {
      street: esriStreet,
      satellite: esriImagery,
      osm: osmStandard,
      topo: esriTopo,
      canvas: esriCanvas,
    };

    // Default to Street
    esriStreet.addTo(map);

    // 2. High-Performance Cadastral Vector Grid (Leaflet.VectorGrid.protobuf)
    if (typeof L !== 'undefined' && L.vectorGrid && L.vectorGrid.protobuf) {
      const vectorGrid = L.vectorGrid.protobuf('/api/v1/tiles/all/{z}/{x}/{y}.pbf', {
        rendererFactory: L.canvas.tile,
        maxNativeZoom: 16,
        minZoom: 14, // STRICT: Hidden below z14 to prevent blue-dot confetti
        vectorTileLayerStyles: {
          cadastral_parcels: (properties: any, zoom: number) => {
            if (zoom < 14) {
              return { fill: false, stroke: false, opacity: 0 };
            }
            return {
              fill: true,
              fillColor: '#38bdf8',
              fillOpacity: 0.07,
              stroke: true,
              color: '#0284c7',
              weight: 1.2,
              opacity: 0.85,
            };
          },
        },
        interactive: true,
        getFeatureId: (f: any) => f.properties?.survey_no || f.id,
      });

      vectorGrid.on('click', (e: any) => {
        const props = e.layer?.properties;
        if (props && props.survey_no) {
          onSelectParcel(selectedVillage || 'Tarluvada', String(props.survey_no));
        }
      });

      vectorGrid.on('mouseover', (e: any) => {
        const props = e.layer?.properties;
        if (props && props.survey_no) {
          L.popup({ className: 'cadastral-tooltip', closeButton: false, offset: [0, -10] })
            .setLatLng(e.latlng)
            .setContent(
              `<div class="text-xs p-1">
                <div class="font-bold text-sky-400">Survey No: ${props.survey_no}</div>
                <div class="text-slate-300 text-[11px]">${selectedVillage || 'Cadastral Parcel'}</div>
                <div class="text-[10px] text-slate-400 mt-1">Click to audit title & zoning</div>
              </div>`
            )
            .openOn(map);
        }
      });

      vectorGrid.on('mouseout', () => {
        map.closePopup();
      });

      vectorGrid.addTo(map);
      vectorGridRef.current = vectorGrid;
    }

    // 3. Add Planning Zoning Overlays
    const zoningLayer = L.layerGroup([
      // VMRDA 2041 Residential / Mixed Development Corridor Polygon
      L.polygon(
        [
          [17.882, 83.365],
          [17.905, 83.378],
          [17.898, 83.398],
          [17.878, 83.385],
        ],
        {
          color: '#10b981',
          weight: 2,
          dashArray: '4, 4',
          fillColor: '#10b981',
          fillOpacity: 0.12,
        }
      ).bindPopup('<div class="p-1 text-xs font-bold text-emerald-400">VMRDA 2041 Master Plan: Mixed Residential & Commercial Zone (FSI: 2.5)</div>'),

      // Section 22A Prohibited Encroachment Zone
      L.polygon(
        [
          [17.888, 83.372],
          [17.895, 83.375],
          [17.892, 83.382],
          [17.886, 83.379],
        ],
        {
          color: '#ef4444',
          weight: 2,
          fillColor: '#ef4444',
          fillOpacity: 0.25,
        }
      ).bindPopup('<div class="p-1 text-xs font-bold text-rose-400">AP Registration Sec 22A Prohibited Government / Assigned Encroachment</div>'),

      // 30m Waterbody Buffer Corridor
      L.polyline(
        [
          [17.875, 83.360],
          [17.892, 83.374],
          [17.910, 83.395],
        ],
        {
          color: '#06b6d4',
          weight: 8,
          opacity: 0.35,
        }
      ).bindPopup('<div class="p-1 text-xs font-bold text-cyan-400">Major Canal / Irrigation Stream 30m Statutory Buffer Zone</div>'),
    ]);

    zoningLayer.addTo(map);
    activeOverlayLayersRef.current['zoning'] = zoningLayer;

    return () => {
      map.remove();
      mapInstanceRef.current = null;
    };
  }, []);

  // Switch Basemaps
  const handleBasemapChange = (mode: BasemapMode) => {
    const map = mapInstanceRef.current;
    if (!map || !baseLayersRef.current) return;

    Object.values(baseLayersRef.current).forEach((layer) => {
      if (map.hasLayer(layer)) map.removeLayer(layer);
    });

    const newLayer = baseLayersRef.current[mode];
    if (newLayer) {
      newLayer.addTo(map);
      setCurrentBasemap(mode);
    }
    setShowBasemapMenu(false);
  };

  // Toggle Vector & Overlay Layers
  const handleToggleLayer = (key: keyof typeof layers) => {
    const updated = { ...layers, [key]: !layers[key] };
    setLayers(updated);

    const map = mapInstanceRef.current;
    if (!map) return;

    if (key === 'cadastral' && vectorGridRef.current) {
      if (updated.cadastral) {
        if (!map.hasLayer(vectorGridRef.current)) map.addLayer(vectorGridRef.current);
      } else {
        if (map.hasLayer(vectorGridRef.current)) map.removeLayer(vectorGridRef.current);
      }
    }

    if (key === 'zoning' && activeOverlayLayersRef.current['zoning']) {
      const zLayer = activeOverlayLayersRef.current['zoning'];
      if (updated.zoning) {
        if (!map.hasLayer(zLayer)) map.addLayer(zLayer);
      } else {
        if (map.hasLayer(zLayer)) map.removeLayer(zLayer);
      }
    }
  };

  // Highlight and Pan to Audited Parcel
  useEffect(() => {
    const L = (window as any).L;
    const map = mapInstanceRef.current;
    if (!map || !auditResult || !L) return;

    // Remove previous highlight
    if (highlightLayerRef.current) {
      map.removeLayer(highlightLayerRef.current);
      highlightLayerRef.current = null;
    }

    // Coordinates default for Tarluvada or parcel center
    let centerLat = 17.892;
    let centerLng = 83.376;

    if (auditResult.village === 'Bakurupalem') {
      centerLat = 17.874;
      centerLng = 83.359;
    } else if (auditResult.village === 'Gambheeram') {
      centerLat = 17.865;
      centerLng = 83.388;
    }

    // Add highlighted polygon for the audited parcel
    const isProhibited = auditResult.risk_grade === 'F';
    const isWarning = auditResult.risk_grade === 'C';
    const color = isProhibited ? '#f43f5e' : isWarning ? '#f59e0b' : '#10b981';

    const highlightPoly = L.circle([centerLat, centerLng], {
      radius: 120,
      color: color,
      weight: 3,
      fillColor: color,
      fillOpacity: 0.35,
    }).addTo(map);

    highlightPoly.bindPopup(
      `<div class="p-2 text-xs">
        <div class="font-bold text-white text-sm mb-1">Sy No: ${auditResult.survey_number}</div>
        <div class="text-slate-300">${auditResult.village}, ${auditResult.mandal}</div>
        <div class="mt-1 font-semibold" style="color: ${color}">Grade ${auditResult.risk_grade} • Risk Score: ${auditResult.composite_risk_score}</div>
      </div>`
    ).openPopup();

    highlightLayerRef.current = highlightPoly;
    map.flyTo([centerLat, centerLng], 15, { duration: 1.2 });
  }, [auditResult]);

  return (
    <div className="relative w-full h-full overflow-hidden">
      {/* Map Canvas */}
      <div ref={mapContainerRef} className="w-full h-full z-0" />

      {/* Floating Basemap & Layer Control Dock (Top Left) */}
      <div className="absolute top-4 left-4 z-20 flex flex-col gap-2">
        <div className="flex items-center gap-1.5 bg-slate-950/90 border border-slate-800 rounded-lg p-1 backdrop-blur shadow-xl">
          {/* Basemap Switcher Button */}
          <button
            onClick={() => {
              setShowBasemapMenu(!showBasemapMenu);
              setShowLayerMenu(false);
            }}
            className={`px-3 py-1.5 rounded-md text-xs font-semibold flex items-center gap-1.5 transition ${
              showBasemapMenu ? 'bg-sky-600 text-white' : 'text-slate-300 hover:bg-slate-800'
            }`}
          >
            <Globe className="w-3.5 h-3.5 text-sky-400" />
            <span className="capitalize">{currentBasemap}</span>
          </button>

          {/* Layer Toggle Button */}
          <button
            onClick={() => {
              setShowLayerMenu(!showLayerMenu);
              setShowBasemapMenu(false);
            }}
            className={`px-3 py-1.5 rounded-md text-xs font-semibold flex items-center gap-1.5 transition ${
              showLayerMenu ? 'bg-sky-600 text-white' : 'text-slate-300 hover:bg-slate-800'
            }`}
          >
            <Layers className="w-3.5 h-3.5 text-indigo-400" />
            <span>Layers</span>
          </button>
        </div>

        {/* Basemap Selection Flyout */}
        {showBasemapMenu && (
          <div className="bg-slate-950/95 border border-slate-800 rounded-lg p-2 backdrop-blur shadow-2xl w-48 flex flex-col gap-1 text-xs">
            <span className="text-[10px] font-semibold text-slate-500 uppercase tracking-wider px-2 py-1">
              Select Enterprise Basemap
            </span>

            <button
              onClick={() => handleBasemapChange('street')}
              className={`flex items-center justify-between px-2.5 py-1.5 rounded-md transition ${
                currentBasemap === 'street' ? 'bg-sky-600/20 text-sky-300 font-semibold' : 'text-slate-300 hover:bg-slate-900'
              }`}
            >
              <div className="flex items-center gap-2">
                <MapIcon className="w-3.5 h-3.5 text-sky-400" />
                <span>Street (Esri)</span>
              </div>
              {currentBasemap === 'street' && <Check className="w-3.5 h-3.5" />}
            </button>

            <button
              onClick={() => handleBasemapChange('satellite')}
              className={`flex items-center justify-between px-2.5 py-1.5 rounded-md transition ${
                currentBasemap === 'satellite' ? 'bg-sky-600/20 text-sky-300 font-semibold' : 'text-slate-300 hover:bg-slate-900'
              }`}
            >
              <div className="flex items-center gap-2">
                <Globe className="w-3.5 h-3.5 text-emerald-400" />
                <span>Satellite (Hybrid)</span>
              </div>
              {currentBasemap === 'satellite' && <Check className="w-3.5 h-3.5" />}
            </button>

            <button
              onClick={() => handleBasemapChange('osm')}
              className={`flex items-center justify-between px-2.5 py-1.5 rounded-md transition ${
                currentBasemap === 'osm' ? 'bg-sky-600/20 text-sky-300 font-semibold' : 'text-slate-300 hover:bg-slate-900'
              }`}
            >
              <div className="flex items-center gap-2">
                <MapIcon className="w-3.5 h-3.5 text-amber-400" />
                <span>OpenStreetMap</span>
              </div>
              {currentBasemap === 'osm' && <Check className="w-3.5 h-3.5" />}
            </button>

            <button
              onClick={() => handleBasemapChange('topo')}
              className={`flex items-center justify-between px-2.5 py-1.5 rounded-md transition ${
                currentBasemap === 'topo' ? 'bg-sky-600/20 text-sky-300 font-semibold' : 'text-slate-300 hover:bg-slate-900'
              }`}
            >
              <div className="flex items-center gap-2">
                <Mountain className="w-3.5 h-3.5 text-teal-400" />
                <span>Topographic (Topo)</span>
              </div>
              {currentBasemap === 'topo' && <Check className="w-3.5 h-3.5" />}
            </button>

            <button
              onClick={() => handleBasemapChange('canvas')}
              className={`flex items-center justify-between px-2.5 py-1.5 rounded-md transition ${
                currentBasemap === 'canvas' ? 'bg-sky-600/20 text-sky-300 font-semibold' : 'text-slate-300 hover:bg-slate-900'
              }`}
            >
              <div className="flex items-center gap-2">
                <Eye className="w-3.5 h-3.5 text-slate-400" />
                <span>Dark Gray Canvas</span>
              </div>
              {currentBasemap === 'canvas' && <Check className="w-3.5 h-3.5" />}
            </button>
          </div>
        )}

        {/* Layer Selection Flyout */}
        {showLayerMenu && (
          <div className="bg-slate-950/95 border border-slate-800 rounded-lg p-2.5 backdrop-blur shadow-2xl w-56 flex flex-col gap-1.5 text-xs">
            <span className="text-[10px] font-semibold text-slate-500 uppercase tracking-wider px-1">
              Active Geospatial Layers
            </span>

            <label className="flex items-center gap-2 px-1 py-1 cursor-pointer text-slate-300 hover:text-white">
              <input
                type="checkbox"
                checked={layers.cadastral}
                onChange={() => handleToggleLayer('cadastral')}
                className="rounded border-slate-700 bg-slate-900 text-sky-500 focus:ring-0"
              />
              <span className="w-2 h-2 rounded-full bg-sky-400"></span>
              <span>Cadastral Parcels (MVT)</span>
            </label>

            <label className="flex items-center gap-2 px-1 py-1 cursor-pointer text-slate-300 hover:text-white">
              <input
                type="checkbox"
                checked={layers.zoning}
                onChange={() => handleToggleLayer('zoning')}
                className="rounded border-slate-700 bg-slate-900 text-emerald-500 focus:ring-0"
              />
              <span className="w-2 h-2 rounded-full bg-emerald-400"></span>
              <span>VMRDA 2041 Master Plan</span>
            </label>

            <label className="flex items-center gap-2 px-1 py-1 cursor-pointer text-slate-300 hover:text-white">
              <input
                type="checkbox"
                checked={layers.prohibited}
                onChange={() => handleToggleLayer('prohibited')}
                className="rounded border-slate-700 bg-slate-900 text-rose-500 focus:ring-0"
              />
              <span className="w-2 h-2 rounded-full bg-rose-400"></span>
              <span>Section 22A Prohibited</span>
            </label>

            <label className="flex items-center gap-2 px-1 py-1 cursor-pointer text-slate-300 hover:text-white">
              <input
                type="checkbox"
                checked={layers.waterbody}
                onChange={() => handleToggleLayer('waterbody')}
                className="rounded border-slate-700 bg-slate-900 text-cyan-500 focus:ring-0"
              />
              <span className="w-2 h-2 rounded-full bg-cyan-400"></span>
              <span>30m Canal/Water Buffer</span>
            </label>
          </div>
        )}
      </div>

      {/* Zoom Level & Parcel Density Intelligence Toast (Bottom Left) */}
      <div className="absolute bottom-4 left-4 z-20 flex items-center gap-3">
        <div className="bg-slate-950/80 border border-slate-800/80 rounded-md px-3 py-1.5 backdrop-blur text-xs flex items-center gap-2 shadow-lg">
          <span className="text-[10px] uppercase font-bold text-slate-500">Zoom:</span>
          <span className="font-mono text-slate-200 font-bold">{currentZoom}</span>
          <span className="text-slate-600">|</span>
          {currentZoom >= 14 ? (
            <span className="text-sky-400 flex items-center gap-1 font-medium">
              <span className="w-1.5 h-1.5 rounded-full bg-sky-400 animate-pulse"></span>
              Vector Cadastre Active
            </span>
          ) : (
            <span className="text-slate-400">
              Zoom to <b className="text-sky-300">z14+</b> for individual survey polygons
            </span>
          )}
        </div>
      </div>
    </div>
  );
};
