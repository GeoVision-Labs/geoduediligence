import React, { useEffect, useRef, useState } from 'react';
import { Layers, Globe, Map as MapIcon, Mountain, Eye, Check, ChevronDown, ChevronUp } from 'lucide-react';
import { BasemapMode, AuditResult } from '../types';

declare const L: any;

type MapLayerKey = 'cadastral' | 'zoning' | 'prohibited' | 'waterbody' | 'roads' | 'boundaries';

interface MapViewProps {
  auditResult: AuditResult | null;
  selectedVillage: string;
  onSelectParcel: (village: string, survey: string) => void;
  mapFocusRequest?: { layer?: MapLayerKey; nonce: number } | null;
}

const ZONE_COLORS: Record<string, string> = {
  'R-1': '#fef08a',
  'MU-1': '#f59e0b',
  'C-1': '#3b82f6',
  'IND-1': '#a855f7',
  'AG-1': '#bbf7d0',
  'PSP-1': '#ef4444',
  'REC-1': '#22c55e',
  'RD-1': '#94a3b8',
  'GZ-1': '#15803d',
  'WZ-1': '#38bdf8',
  'BZ-1': '#a16207',
  'ESZ-1': '#16a34a',
  'SP-1': '#1e3a8a',
};

export const MapView: React.FC<MapViewProps> = ({
  auditResult,
  selectedVillage,
  onSelectParcel,
  mapFocusRequest,
}) => {
  const mapContainerRef = useRef<HTMLDivElement>(null);
  const mapInstanceRef = useRef<any>(null);
  const baseLayersRef = useRef<Record<string, any>>({});
  const vectorLayersRef = useRef<Record<string, any>>({});
  const highlightLayerRef = useRef<any>(null);

  const [currentBasemap, setCurrentBasemap] = useState<BasemapMode>('street');
  const [currentZoom, setCurrentZoom] = useState<number>(11);
  const [showBasemapMenu, setShowBasemapMenu] = useState(false);
  const [showLayerMenu, setShowLayerMenu] = useState(false);
  const [showLegend, setShowLegend] = useState<boolean>(() =>
    typeof window !== 'undefined' ? window.innerWidth >= 768 : true
  );

  const [layers, setLayers] = useState({
    cadastral: true,
    zoning: false,
    prohibited: true,
    waterbody: true,
    roads: false,
    boundaries: false,
  });

  useEffect(() => {
    const L = (window as any).L;
    if (!mapContainerRef.current || mapInstanceRef.current || !L) return;

    // Initialize Leaflet Map centered on full VMRDA Master Plan 2041 region (P1 - P6)
    const map = L.map(mapContainerRef.current, {
      center: [17.78, 83.20],
      zoom: 11,
      zoomControl: false,
    });
    mapInstanceRef.current = map;

    L.control.zoom({ position: 'topright' }).addTo(map);
    map.on('zoomend', () => setCurrentZoom(map.getZoom()));

    // Enterprise Basemaps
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
    esriStreet.addTo(map);

    // Live MVT Vector Tile Layers from /api/v1/tiles/{layer}/{z}/{x}/{y}.pbf (Part 1 Real Layers)
    if (typeof L !== 'undefined' && L.vectorGrid && L.vectorGrid.protobuf) {
      // 1. VMRDA 2041 Zoning (z10 - z17)
      const zoningTile = L.vectorGrid.protobuf('/api/v1/tiles/vmrda_zoning/{z}/{x}/{y}.pbf', {
        rendererFactory: L.canvas.tile,
        minZoom: 10,
        maxNativeZoom: 16,
        vectorTileLayerStyles: {
          vmrda_zoning: (p: any) => {
            const col = ZONE_COLORS[p?.zone_code] || '#94a3b8';
            return {
              fill: true,
              fillColor: col,
              fillOpacity: 0.28,
              stroke: true,
              color: col,
              weight: 0.8,
              opacity: 0.65,
            };
          },
        },
      });
      vectorLayersRef.current.zoning = zoningTile;

      // 2. Waterbodies, 9m/30m Setbacks & CRZ Coastline (z10 - z17)
      const waterTile = L.vectorGrid.protobuf('/api/v1/tiles/water_buffers/{z}/{x}/{y}.pbf', {
        rendererFactory: L.canvas.tile,
        minZoom: 10,
        maxNativeZoom: 16,
        vectorTileLayerStyles: {
          water_buffers: (p: any) => {
            const lt = p?.layer_type;
            if (lt === 'waterbody' || lt === 'sea_coast_water') {
              return { fill: true, fillColor: '#0ea5e9', fillOpacity: 0.35, stroke: true, color: '#0284c7', weight: 1 };
            }
            if (lt === 'water_buffer_9m' || lt === 'water_buffer_30m') {
              return { fill: true, fillColor: '#06b6d4', fillOpacity: 0.25, stroke: true, color: '#0891b2', weight: 1, dashArray: '3,3' };
            }
            if (lt === 'crz_200m_ndz') {
              return { fill: true, fillColor: '#6366f1', fillOpacity: 0.26, stroke: true, color: '#4f46e5', weight: 1.5 };
            }
            return { fill: true, fillColor: '#818cf8', fillOpacity: 0.14, stroke: true, color: '#6366f1', weight: 1, dashArray: '4,4' };
          },
        },
      });
      waterTile.addTo(map);
      vectorLayersRef.current.waterbody = waterTile;

      // 3. Restricted / Protected Zones (Forest, Hills, Eco-sensitive, Industrial 50m Buffer)
      const restrictedTile = L.vectorGrid.protobuf('/api/v1/tiles/restricted_zones/{z}/{x}/{y}.pbf', {
        rendererFactory: L.canvas.tile,
        minZoom: 10,
        maxNativeZoom: 16,
        vectorTileLayerStyles: {
          restricted_zones: (p: any) => {
            const rt = p?.restriction_type;
            const col = rt === 'industrial_50m_green_buffer' ? '#f59e0b' : '#e11d48';
            return {
              fill: true,
              fillColor: col,
              fillOpacity: 0.24,
              stroke: true,
              color: col,
              weight: 1.2,
              dashArray: '4,3',
            };
          },
        },
      });
      restrictedTile.addTo(map);
      vectorLayersRef.current.prohibited = restrictedTile;

      // 4. Roads, Widening Corridors & Railways (z10 - z17)
      const roadsTile = L.vectorGrid.protobuf('/api/v1/tiles/roads/{z}/{x}/{y}.pbf', {
        rendererFactory: L.canvas.tile,
        minZoom: 10,
        maxNativeZoom: 16,
        vectorTileLayerStyles: {
          roads: (p: any) => {
            const rc = p?.road_class;
            if (rc === 'national_highway') return { color: '#dc2626', weight: 3, opacity: 0.9 };
            if (rc === 'state_highway') return { color: '#16a34a', weight: 2.5, opacity: 0.9 };
            if (rc === 'major_district_road') return { color: '#0284c7', weight: 2, opacity: 0.85 };
            if (rc === 'other_district_road') return { color: '#60a5fa', weight: 1.6, opacity: 0.8 };
            if (rc === 'proposed_master_plan_road' || rc === 'existing_road_masterplan_row') {
              return { color: '#f97316', weight: 2, opacity: 0.85, dashArray: '5,3' };
            }
            return { fill: true, fillColor: '#94a3b8', fillOpacity: 0.2, stroke: true, color: '#64748b', weight: 0.8 };
          },
        },
      });
      const wideningTile = L.vectorGrid.protobuf('/api/v1/tiles/road_widening_buffers/{z}/{x}/{y}.pbf', {
        rendererFactory: L.canvas.tile,
        minZoom: 12,
        maxNativeZoom: 16,
        vectorTileLayerStyles: {
          road_widening_buffers: (p: any) => {
            if (p?.feature_role === 'proposed_for_widening_marker') {
              return { radius: 4, fill: true, fillColor: '#ec4899', fillOpacity: 0.9, color: '#ffffff', weight: 1 };
            }
            return { fill: true, fillColor: '#ec4899', fillOpacity: 0.2, stroke: true, color: '#db2777', weight: 1 };
          },
        },
      });
      const railTile = L.vectorGrid.protobuf('/api/v1/tiles/railways/{z}/{x}/{y}.pbf', {
        rendererFactory: L.canvas.tile,
        minZoom: 10,
        maxNativeZoom: 16,
        vectorTileLayerStyles: {
          railways: { color: '#1e293b', weight: 2.5, opacity: 0.9, dashArray: '6,4' },
        },
      });
      const infraGroup = L.layerGroup([wideningTile, roadsTile, railTile]);
      vectorLayersRef.current.roads = infraGroup;

      // 5. Administrative Boundaries (VMRDA, District, Mandal, Village)
      const adminTile = L.vectorGrid.protobuf('/api/v1/tiles/admin_boundaries/{z}/{x}/{y}.pbf', {
        rendererFactory: L.canvas.tile,
        minZoom: 10,
        maxNativeZoom: 16,
        vectorTileLayerStyles: {
          admin_boundaries: (p: any) => {
            const bt = p?.boundary_type;
            if (p?.feature_type === 'admin_polygon') {
              return { fill: false, stroke: true, color: bt === 'mandal_polygon' ? '#1e3a8a' : '#7f1d1d', weight: bt === 'mandal_polygon' ? 1.5 : 0.8, opacity: 0.45 };
            }
            if (bt === 'vmrda_boundary') return { color: '#0f172a', weight: 2.5, opacity: 0.85 };
            if (bt === 'district_boundary') return { color: '#dc2626', weight: 1.8, opacity: 0.8, dashArray: '6,4' };
            if (bt === 'mandal_boundary') return { color: '#1d4ed8', weight: 1.5, opacity: 0.75, dashArray: '4,3' };
            return { color: '#7f1d1d', weight: 1.1, opacity: 0.7 };
          },
        },
      });
      vectorLayersRef.current.boundaries = adminTile;

      // 6. Cadastral Parcels (STRICT z14+ footprints)
      const cadastralTile = L.vectorGrid.protobuf('/api/v1/tiles/cadastral_parcels/{z}/{x}/{y}.pbf', {
        rendererFactory: L.canvas.tile,
        maxNativeZoom: 16,
        minZoom: 14,
        vectorTileLayerStyles: {
          cadastral_parcels: (p: any, zoom: number) => {
            if (zoom < 14) return { fill: false, stroke: false, opacity: 0 };
            const is22a = Boolean(p?.section_22a);
            return {
              fill: true,
              fillColor: is22a ? '#f43f5e' : '#38bdf8',
              fillOpacity: 0.12,
              stroke: true,
              color: is22a ? '#e11d48' : '#0284c7',
              weight: 1.1,
              opacity: 0.85,
            };
          },
        },
        interactive: true,
        getFeatureId: (f: any) => f.properties?.parcel_uid || f.properties?.survey_no || f.id,
      });

      cadastralTile.on('click', (e: any) => {
        const props = e.layer?.properties;
        if (props && props.survey_no) {
          onSelectParcel(props.village_name || selectedVillage || 'Nakkapalle', String(props.survey_no));
        }
      });

      cadastralTile.on('mouseover', (e: any) => {
        const props = e.layer?.properties;
        if (props && props.survey_no) {
          L.popup({ className: 'cadastral-tooltip', closeButton: false, offset: [0, -10] })
            .setLatLng(e.latlng)
            .setContent(
              `<div class="text-xs p-1">
                <div class="font-bold text-sky-400">Survey No: ${props.survey_no}</div>
                <div class="text-slate-300 text-xs">${props.village_name || 'VMRDA 2041'} (${props.zone_code || 'AG-1'})</div>
                <div class="text-xs text-slate-400 mt-0.5">${props.extent_acres ? `${props.extent_acres} ac • ` : ''}Click to audit</div>
              </div>`
            )
            .openOn(map);
        }
      });

      cadastralTile.on('mouseout', () => map.closePopup());
      cadastralTile.addTo(map);
      vectorLayersRef.current.cadastral = cadastralTile;
    }

    return () => {
      map.remove();
      mapInstanceRef.current = null;
    };
  }, []);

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

  const handleToggleLayer = (key: keyof typeof layers) => {
    const updated = { ...layers, [key]: !layers[key] };
    setLayers(updated);
    const map = mapInstanceRef.current;
    const layerRef = vectorLayersRef.current[key];
    if (!map || !layerRef) return;

    if (updated[key]) {
      if (!map.hasLayer(layerRef)) map.addLayer(layerRef);
    } else {
      if (map.hasLayer(layerRef)) map.removeLayer(layerRef);
    }
  };

  // Highlight audited parcel polygon & pan directly to real coordinates
  useEffect(() => {
    const L = (window as any).L;
    const map = mapInstanceRef.current;
    if (!map || !auditResult || !L) return;

    if (highlightLayerRef.current) {
      map.removeLayer(highlightLayerRef.current);
      highlightLayerRef.current = null;
    }

    const centerLat = auditResult.coordinates?.latitude ?? 17.432;
    const centerLng = auditResult.coordinates?.longitude ?? 82.665;
    const isProhibited = auditResult.risk_grade === 'F';
    const isWarning = auditResult.risk_grade === 'C' || auditResult.risk_grade === 'B';
    const color = isProhibited ? '#f43f5e' : isWarning ? '#f59e0b' : '#10b981';

    let highlightLayer: any;
    let popupTarget: any;
    if (auditResult.geometry) {
      const geojsonFeature = { type: 'Feature', geometry: auditResult.geometry, properties: {} };
      const mainLayer = L.geoJSON(geojsonFeature, {
        style: {
          color,
          weight: 4,
          opacity: 1,
          fillColor: color,
          fillOpacity: 0.28,
        },
      });
      if (L.featureGroup) {
        const haloLayer = L.geoJSON(geojsonFeature, {
          style: {
            color: '#ffffff',
            weight: 7,
            opacity: 0.9,
            fill: false,
          },
        });
        highlightLayer = L.featureGroup([haloLayer, mainLayer]).addTo(map);
      } else {
        highlightLayer = mainLayer.addTo(map);
      }
      popupTarget = mainLayer;
      map.flyToBounds(highlightLayer.getBounds(), { maxZoom: 16, padding: [60, 60], duration: 1.0 });
    } else {
      const mainCircle = L.circle([centerLat, centerLng], {
        radius: 100,
        color,
        weight: 4,
        opacity: 1,
        fillColor: color,
        fillOpacity: 0.28,
      });
      if (L.featureGroup) {
        const haloCircle = L.circle([centerLat, centerLng], {
          radius: 100,
          color: '#ffffff',
          weight: 7,
          opacity: 0.9,
          fill: false,
        });
        highlightLayer = L.featureGroup([haloCircle, mainCircle]).addTo(map);
      } else {
        highlightLayer = mainCircle.addTo(map);
      }
      popupTarget = mainCircle;
      map.flyTo([centerLat, centerLng], 15, { duration: 1.0 });
    }

    popupTarget
      .bindPopup(
        `<div class="p-2 text-xs">
          <div class="font-bold text-white text-sm mb-1">Sy No: ${auditResult.survey_number}</div>
          <div class="text-slate-300">${auditResult.village}, ${auditResult.mandal}</div>
          <div class="mt-1 font-semibold" style="color: ${color}">Grade ${auditResult.risk_grade} • Risk Score: ${auditResult.composite_risk_score}</div>
        </div>`
      )
      .openPopup();

    highlightLayerRef.current = highlightLayer;
  }, [auditResult]);

  // Inspector-to-Map sync: enable requested layer and re-center on selected parcel
  useEffect(() => {
    if (!mapFocusRequest) return;
    const map = mapInstanceRef.current;
    if (!map) return;

    const targetLayer = mapFocusRequest.layer;
    if (targetLayer) {
      setLayers((prev) => (prev[targetLayer] ? prev : { ...prev, [targetLayer]: true }));
      const layerRef = vectorLayersRef.current[targetLayer];
      if (layerRef && !map.hasLayer(layerRef)) {
        map.addLayer(layerRef);
      }
    }

    if (highlightLayerRef.current && typeof highlightLayerRef.current.getBounds === 'function') {
      map.flyToBounds(highlightLayerRef.current.getBounds(), { maxZoom: 16, padding: [60, 60], duration: 0.8 });
    } else if (auditResult?.coordinates) {
      map.flyTo([auditResult.coordinates.latitude, auditResult.coordinates.longitude], 15, { duration: 0.8 });
    }
  }, [mapFocusRequest]);

  return (
    <div className="relative w-full h-full min-h-[280px] overflow-hidden">
      <div ref={mapContainerRef} className="w-full h-full z-0" />

      {/* Floating Basemap & Layer Control Dock (Top Left) */}
      <div className="absolute top-4 left-4 z-20 flex flex-col gap-2">
        <div className="flex items-center gap-1.5 bg-slate-950/90 border border-slate-800 rounded-lg p-1 backdrop-blur">
          <button
            type="button"
            onClick={() => {
              setShowBasemapMenu(!showBasemapMenu);
              setShowLayerMenu(false);
            }}
            aria-expanded={showBasemapMenu}
            aria-label="Choose map base layer"
            className={`min-h-10 px-3 py-2 rounded-md text-sm font-semibold flex items-center gap-1.5 transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-300 ${
              showBasemapMenu ? 'bg-sky-600 text-white' : 'text-slate-300 hover:bg-slate-800'
            }`}
          >
            <Globe className="w-3.5 h-3.5 text-sky-400" />
            <span className="capitalize">{currentBasemap}</span>
          </button>

          <button
            type="button"
            onClick={() => {
              setShowLayerMenu(!showLayerMenu);
              setShowBasemapMenu(false);
            }}
            aria-expanded={showLayerMenu}
            aria-label="Toggle map layers"
            className={`min-h-10 px-3 py-2 rounded-md text-sm font-semibold flex items-center gap-1.5 transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-300 ${
              showLayerMenu ? 'bg-sky-600 text-white' : 'text-slate-300 hover:bg-slate-800'
            }`}
          >
            <Layers className="w-3.5 h-3.5 text-indigo-400" />
            <span>Layers</span>
          </button>
        </div>

        {showBasemapMenu && (
          <div className="bg-slate-950/95 border border-slate-800 rounded-lg p-2 backdrop-blur w-52 flex flex-col gap-1 text-xs">
            <span className="text-xs font-semibold text-slate-300 px-2 py-1">
              Basemap
            </span>
            {[
              { id: 'street', label: 'Street (Esri)', icon: MapIcon, color: 'text-sky-400' },
              { id: 'satellite', label: 'Satellite (Hybrid)', icon: Globe, color: 'text-emerald-400' },
              { id: 'osm', label: 'OpenStreetMap', icon: MapIcon, color: 'text-amber-400' },
              { id: 'topo', label: 'Topographic (Topo)', icon: Mountain, color: 'text-teal-400' },
              { id: 'canvas', label: 'Dark Gray Canvas', icon: Eye, color: 'text-slate-400' },
            ].map(({ id, label, icon: Icon, color }) => (
              <button
                type="button"
                key={id}
                onClick={() => handleBasemapChange(id as BasemapMode)}
                className={`flex items-center justify-between px-2.5 py-1.5 rounded-md text-xs transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-300 ${
                  currentBasemap === id ? 'bg-sky-600/20 text-sky-300 font-semibold' : 'text-slate-300 hover:bg-slate-900'
                }`}
              >
                <div className="flex items-center gap-2">
                  <Icon className={`w-3.5 h-3.5 ${color}`} />
                  <span>{label}</span>
                </div>
                {currentBasemap === id && <Check className="w-3.5 h-3.5" />}
              </button>
            ))}
          </div>
        )}

        {showLayerMenu && (
          <div className="bg-slate-950/95 border border-slate-800 rounded-lg p-2.5 backdrop-blur w-64 flex flex-col gap-1.5 text-xs">
            <span className="text-xs font-semibold text-slate-300 px-1">
              Map layers · VMRDA 2041 (P1–P6)
            </span>

            {[
              { key: 'cadastral', label: 'Cadastral Parcels (z14+)', dot: 'bg-sky-400', text: 'text-sky-500' },
              { key: 'zoning', label: 'VMRDA 2041 Zoning', dot: 'bg-emerald-400', text: 'text-emerald-500' },
              { key: 'prohibited', label: 'Restricted / Protected & Sec 22A', dot: 'bg-rose-400', text: 'text-rose-500' },
              { key: 'waterbody', label: '30m Water & CRZ Buffers', dot: 'bg-cyan-400', text: 'text-cyan-500' },
              { key: 'roads', label: 'Roads, Widening & Railways', dot: 'bg-orange-400', text: 'text-orange-500' },
              { key: 'boundaries', label: 'Admin Boundaries (Village/Mandal)', dot: 'bg-indigo-400', text: 'text-indigo-500' },
            ].map(({ key, label, dot, text }) => (
              <label key={key} className="flex min-h-10 items-center gap-2 px-1 py-1 cursor-pointer text-sm text-slate-200 hover:text-white rounded focus-within:outline focus-within:outline-2 focus-within:outline-sky-300">
                <input
                  type="checkbox"
                  checked={layers[key as keyof typeof layers]}
                  onChange={() => handleToggleLayer(key as keyof typeof layers)}
                  className={`rounded border-slate-700 bg-slate-900 ${text} focus:ring-0 focus-visible:outline-none`}
                />
                <span className={`w-2 h-2 rounded-full ${dot}`}></span>
                <span>{label}</span>
              </label>
            ))}
          </div>
        )}
      </div>

      {/* Zoom Level Toast (Bottom Left) */}
      <div className="absolute bottom-16 md:bottom-4 left-4 z-20 flex items-center gap-3">
        <div className="bg-slate-950/90 border border-slate-800 rounded-md px-3 py-1.5 backdrop-blur text-xs flex items-center gap-2">
          {currentZoom >= 14 ? (
            <span className="text-sky-300 font-medium">
              Zoom {currentZoom} · Parcel boundaries visible
            </span>
          ) : (
            <span className="text-slate-300">
              Zoom {currentZoom} · Zoom to z14+ for parcel boundaries
            </span>
          )}
        </div>
      </div>

      {/* Collapsible Map Legend (Bottom Right) */}
      <div className="absolute bottom-16 md:bottom-4 right-4 z-20">
        <div className="bg-slate-950/95 border border-slate-800 rounded-lg backdrop-blur text-xs w-60 overflow-hidden">
          <button
            type="button"
            onClick={() => setShowLegend((prev) => !prev)}
            aria-expanded={showLegend}
            className="w-full flex items-center justify-between px-3 py-2 text-xs font-semibold text-slate-200 hover:bg-slate-900 transition focus-visible:outline focus-visible:outline-2 focus-visible:outline-sky-300"
          >
            <span>Map Legend</span>
            {showLegend ? (
              <ChevronDown className="w-3.5 h-3.5 text-slate-400" />
            ) : (
              <ChevronUp className="w-3.5 h-3.5 text-slate-400" />
            )}
          </button>

          {showLegend && (
            <div className="px-3 pb-2.5 pt-1 border-t border-slate-800 space-y-1.5">
              <div className="flex items-center gap-2 text-xs text-slate-200">
                <span className="w-3 h-3 rounded-sm border-2 border-emerald-400 ring-1 ring-white/80 shrink-0" />
                <span>Selected parcel (status ring)</span>
              </div>
              <div className="flex items-center gap-2 text-xs text-slate-200">
                <span className="w-3 h-3 rounded-sm bg-sky-400/25 border border-sky-400 shrink-0" />
                <span>Cadastral parcels (z14+)</span>
              </div>
              <div className="flex items-center gap-2 text-xs text-slate-200">
                <span className="w-3 h-3 rounded-sm bg-rose-500/25 border border-rose-400 shrink-0" />
                <span>Sec 22A / Restricted</span>
              </div>
              <div className="flex items-center gap-2 text-xs text-slate-200">
                <span className="w-3 h-3 rounded-sm bg-cyan-500/25 border border-cyan-400 shrink-0" />
                <span>30m Water &amp; CRZ buffer</span>
              </div>
              <div className="flex items-center gap-2 text-xs text-slate-300">
                <span className="w-3 h-1 rounded-full bg-orange-400 shrink-0" />
                <span>
                  Roads &amp; Widening {!layers.roads && <span className="text-slate-400">(hidden)</span>}
                </span>
              </div>
              <div className="flex items-center gap-2 text-xs text-slate-300">
                <span className="w-3 h-3 rounded-sm bg-emerald-500/25 border border-emerald-400 shrink-0" />
                <span>
                  VMRDA 2041 Zoning {!layers.zoning && <span className="text-slate-400">(hidden)</span>}
                </span>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
