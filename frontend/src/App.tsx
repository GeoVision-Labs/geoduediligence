import React, { useState, useEffect } from 'react';
import { Header } from './components/Header';
import { Omnibar } from './components/Omnibar';
import { MapView } from './components/MapView';
import { Inspector } from './components/Inspector';
import { BatchAuditModal } from './components/BatchAuditModal';
import { DocumentVerifyModal } from './components/DocumentVerifyModal';
import { api } from './services/api';
import { AuditResult, VillageSummary } from './types';

type MapLayerKey = 'cadastral' | 'zoning' | 'prohibited' | 'waterbody' | 'roads' | 'boundaries';

export const App: React.FC = () => {
  const [villages, setVillages] = useState<VillageSummary[]>([]);
  const [selectedVillage, setSelectedVillage] = useState<string>('Kagitha');
  const [surveyNumber, setSurveyNumber] = useState<string>('69');
  const [auditResult, setAuditResult] = useState<AuditResult | null>(null);
  const [auditError, setAuditError] = useState<string | null>(null);
  const [lastQuery, setLastQuery] = useState<{
    village: string;
    surveyNo: string;
    mandal?: string;
    district?: string;
  } | null>(null);
  const [loading, setLoading] = useState<boolean>(false);
  const [isBatchOpen, setIsBatchOpen] = useState<boolean>(false);
  const [isDocVerifyOpen, setIsDocVerifyOpen] = useState<boolean>(false);
  const [inspectorOpen, setInspectorOpen] = useState(false);
  const [mapFocusRequest, setMapFocusRequest] = useState<{ layer?: MapLayerKey; nonce: number } | null>(null);

  const handleFocusMapLayer = (layer?: MapLayerKey) => {
    setMapFocusRequest({ layer, nonce: Date.now() });
    if (window.innerWidth < 768) setInspectorOpen(false);
  };

  useEffect(() => {
    api
      .getVillages()
      .then((data) => {
        setVillages(data);
        if (data.length > 0) {
          setSelectedVillage(data[0].name);
        }
      })
      .catch((err) => {
        console.error('Failed to load villages:', err);
      });
  }, []);

  const handleAudit = async (village: string, survey: string, mandal?: string, district?: string) => {
    setLastQuery({ village, surveyNo: survey, mandal, district });
    setAuditError(null);
    setLoading(true);
    try {
      const result = await api.auditParcel(village, survey, mandal, district);
      result.is_demo = false;
      setAuditResult(result);
      setInspectorOpen(true);
    } catch (err) {
      console.error('Audit failed:', err);
      setAuditResult(null);
      setAuditError(
        err instanceof Error && err.message
          ? err.message
          : 'Unable to retrieve parcel review from the backend. Please verify connectivity and try again.'
      );
      setInspectorOpen(true);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col h-dvh min-h-0 w-full overflow-hidden bg-slate-950 text-slate-100">
      {/* Top Header */}
      <Header
        onOpenBatch={() => setIsBatchOpen(true)}
        onOpenDocVerify={() => setIsDocVerifyOpen(true)}
        activeReportId={auditResult?.report_id}
      />

      {/* Omnibar Controls */}
      <Omnibar
        villages={villages}
        selectedVillage={selectedVillage}
        surveyNumber={surveyNumber}
        onVillageChange={setSelectedVillage}
        onSurveyChange={setSurveyNumber}
        onAudit={handleAudit}
        loading={loading}
      />

      {/* Main Workspace (Map Viewport + Right Inspector Panel) */}
      <div className="relative flex min-h-0 flex-1 overflow-hidden">
        {/* Left / Center Map Viewport */}
        <div className="flex-1 relative">
          <MapView
            auditResult={auditResult}
            selectedVillage={selectedVillage}
            mapFocusRequest={mapFocusRequest}
            onSelectParcel={(village, survey) => {
              setSelectedVillage(village);
              setSurveyNumber(survey);
              handleAudit(village, survey);
            }}
          />
        </div>

        {/* Right Inspector Drawer */}
        <div className={`${inspectorOpen || Boolean(auditError) ? 'flex' : 'hidden'} absolute inset-0 z-30 md:static md:z-auto md:flex md:w-[400px] lg:w-[440px] xl:w-[480px] md:shrink-0 md:h-full`}>
          <Inspector
            auditResult={auditResult}
            auditError={auditError}
            onFocusMapLayer={handleFocusMapLayer}
            onRetry={() =>
              lastQuery &&
              handleAudit(lastQuery.village, lastQuery.surveyNo, lastQuery.mandal, lastQuery.district)
            }
            onClose={() => {
              setInspectorOpen(false);
              setAuditError(null);
            }}
            onAuditScenario={(village, survey) => {
              setSelectedVillage(village);
              setSurveyNumber(survey);
              handleAudit(village, survey);
            }}
            onOpenLoanSimulator={() => {
              // Switches to Tab 5 inside Inspector
            }}
          />
        </div>
        <button type="button" onClick={() => setInspectorOpen(true)} className="md:hidden absolute bottom-4 right-4 z-20 rounded-full bg-sky-600 px-4 py-3 text-sm font-semibold text-white shadow-xl focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sky-300">
          {auditResult ? 'Open audit results' : auditError ? 'View error details' : 'Coverage details'}
        </button>
      </div>

      {/* Batch Portfolio Modal */}
      <BatchAuditModal
        isOpen={isBatchOpen}
        onClose={() => setIsBatchOpen(false)}
        onSelectAudit={(v, s) => {
          setSelectedVillage(v);
          setSurveyNumber(s);
          handleAudit(v, s);
        }}
      />

      {/* EC / Sale Deed PDF Cross-Verification Modal */}
      <DocumentVerifyModal
        isOpen={isDocVerifyOpen}
        onClose={() => setIsDocVerifyOpen(false)}
        onApplyAuditResult={(result) => {
          setSelectedVillage(result.village);
          setSurveyNumber(result.survey_number);
          setAuditError(null);
          setAuditResult({ ...result, is_demo: false });
          setInspectorOpen(true);
        }}
      />
    </div>
  );
};

export default App;
