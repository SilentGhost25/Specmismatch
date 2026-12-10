import React, { useRef, useState, useEffect } from 'react';
import {
  AlertTriangle, Wrench, Layers, Columns, Eye, Microscope,
  Network, BarChart3, Database, FileCode, CheckCircle2, Info, X, Sparkles,
  FolderKanban, FileWarning, FileText, Box, PanelLeft, PanelRight, ArrowLeft,
} from 'lucide-react';
import { useCanvasStore } from '../../store/useCanvasStore';
import { useProjectStore } from '../../store/useProjectStore';
import { useAuditStore } from '../../store/useAuditStore';
import { useSimulationStore } from '../../store/useSimulationStore';
import { CanvasControls } from './CanvasControls';
import { InteractiveLoupe } from './InteractiveLoupe';
import { ScaleRulerCaliper } from './ScaleRulerCaliper';
import { BezierConnector } from './BezierConnector';
import { CADAnnotationOverlay } from './CADAnnotationOverlay';
import { Minimap } from './Minimap';
import { StructuralCrossSectionSvg } from './StructuralCrossSectionSvg';
import { KnowledgeGraphView } from '../views/KnowledgeGraphView';
import { TakeoffCarbonRiskView } from '../views/TakeoffCarbonRiskView';
import { ForensicsLabView } from '../views/ForensicsLabView';
import { DuckDBLedgerView } from '../views/DuckDBLedgerView';
import { ProjectDashboard } from '../views/ProjectDashboard';
import { FindingsWorkspace } from '../views/FindingsWorkspace';
import { DocumentViewer } from '../views/DocumentViewer';
import { BuildingTwin3DView } from '../views/BuildingTwin3DView';
import { LifecycleSandboxView } from '../views/LifecycleSandboxView';
import { apiClient } from '../../services/apiClient';
import { RegionDecision, TakeoffComponent } from '../../types/api';

export const BlueprintCanvas: React.FC = () => {
  const containerRef = useRef<HTMLDivElement>(null);
  const runId = useProjectStore((s) => s.runId);
  const activeDocId = useProjectStore((s) => s.activeDocId);
  const setActiveDocId = useProjectStore((s) => s.setActiveDocId);
  const activePage = useProjectStore((s) => s.activePage);
  const setActivePage = useProjectStore((s) => s.setActivePage);
  const sheetMeta = useProjectStore((s) => s.sheetMeta);
  const documents = useProjectStore((s) => s.documents);
  const takeoffSummary = useProjectStore((s) => s.takeoffSummary);
  const regionDecisions = useProjectStore((s) => s.regionDecisions);
  const polygonLoops = useProjectStore((s) => s.polygonLoops);
  const telemetry = useProjectStore((s) => s.telemetry);
  const lastFixResult = useProjectStore((s) => s.lastFixResult);
  const setLastFixResult = useProjectStore((s) => s.setLastFixResult);

  const currentPageMeta = sheetMeta?.pages?.find((p) => p.page_num === activePage) || sheetMeta?.pages?.[0];
  const SHEET_WIDTH_PT = currentPageMeta?.width_pt || 841.89;
  const SHEET_HEIGHT_PT = currentPageMeta?.height_pt || 595.28;
  const totalPages = sheetMeta?.page_count || 1;

  const zoom = useCanvasStore((s) => s.zoom);
  const setZoom = useCanvasStore((s) => s.setZoom);
  const pan = useCanvasStore((s) => s.pan);
  const setPan = useCanvasStore((s) => s.setPan);
  const activeTool = useCanvasStore((s) => s.activeTool);
  const setHoveredBox = useCanvasStore((s) => s.setHoveredBox);
  const caliperPoints = useCanvasStore((s) => s.caliperPoints);
  const addCaliperPoint = useCanvasStore((s) => s.addCaliperPoint);

  const findings = useAuditStore((s) => s.findings);
  const selectedFindingId = useAuditStore((s) => s.selectedFindingId);
  const selectFinding = useAuditStore((s) => s.selectFinding);
  const openRemediation = useAuditStore((s) => s.openRemediation);

  const {
    viewMode, setViewMode,
    splitMode, setSplitMode,
    opticalDiffMode, setOpticalDiffMode,
    blinkSpeedMs,
    preprocessMethod, setPreprocessMethod,
    layers, toggleLayer,
    sidebarOpen, toggleSidebar,
    inspectorOpen, toggleInspector,
  } = useSimulationStore();

  const [mousePos, setMousePos] = useState({ x: 0, y: 0 });
  const [isDragging, setIsDragging] = useState(false);
  const [dragStart, setDragStart] = useState({ x: 0, y: 0 });
  const [blinkState, setBlinkState] = useState<'A' | 'B'>('A');
  const [inspectedComp, setInspectedComp] = useState<TakeoffComponent | null>(null);
  const [inspectedDecision, setInspectedDecision] = useState<RegionDecision | null>(null);
  const [activeProjectId, setActiveProjectId] = useState<string | null>(null);
  const [activeProjectRunId, setActiveProjectRunId] = useState<string | null>(null);
  const effectiveProjectId = activeProjectId || (runId ? `prj-${runId.slice(0, 8).toLowerCase()}` : 'demo-project');
  const effectiveRunId = activeProjectRunId || runId || 'demo-run';
  const realFindingsRunId = activeProjectRunId || runId || null;

  useEffect(() => {
    if (opticalDiffMode !== 'blink') return;
    const t = setInterval(() => {
      setBlinkState((prev) => (prev === 'A' ? 'B' : 'A'));
    }, blinkSpeedMs);
    return () => clearInterval(t);
  }, [opticalDiffMode, blinkSpeedMs]);

  const sheetUrl = runId && activeDocId ? apiClient.getSheetImageUrl(runId, activeDocId, preprocessMethod, activePage) : '';

  // Partner sheet for Cross-Sheet Split Compare or Optical Overlay
  const partnerDocId =
    splitMode === 'before_after' && lastFixResult
      ? lastFixResult.patched_doc_id
      : documents.find((d) => d.doc_id !== activeDocId)?.doc_id || null;
  const partnerSheetUrl = runId && partnerDocId ? apiClient.getSheetImageUrl(runId, partnerDocId) : '';

  const handleMouseDown = (e: React.MouseEvent) => {
    if (viewMode !== 'blueprint') return;
    if (activeTool === 'pan' || e.button === 1 || e.buttons === 4) {
      setIsDragging(true);
      setDragStart({ x: e.clientX - pan.x, y: e.clientY - pan.y });
    } else if (activeTool === 'caliper') {
      const rect = containerRef.current?.getBoundingClientRect();
      if (rect) addCaliperPoint({ x: e.clientX - rect.left, y: e.clientY - rect.top });
    }
  };

  const handleMouseMove = (e: React.MouseEvent) => {
    const rect = containerRef.current?.getBoundingClientRect();
    if (rect) setMousePos({ x: e.clientX - rect.left, y: e.clientY - rect.top });
    if (isDragging) setPan({ x: e.clientX - dragStart.x, y: e.clientY - dragStart.y });
  };

  const handleMouseUp = () => setIsDragging(false);

  const handleWheel = (e: React.WheelEvent) => {
    if (viewMode !== 'blueprint') return;
    e.preventDefault();
    setZoom(zoom * (e.deltaY < 0 ? 1.1 : 0.9));
  };

  const docDecisions = regionDecisions.filter((rd) => rd.doc_id === activeDocId);
  const verifiedComps = (takeoffSummary?.components || []).filter(
    (c) => c.status === 'verified' && c.drawing_bbox && (c.drawing_doc === activeDocId || activeDocId === 'Drawing.pdf')
  );
  const docLoops = (polygonLoops?.loops || []).filter((lp) => lp.doc_id === activeDocId);
  const ledgerCounts = telemetry?.ledger_counts || {};

  // Bezier connector start/end in Cross-Sheet Split Mode when a finding spans two sheets
  const activeFinding = findings.find((f) => f.finding_id === selectedFindingId);
  const evLeft = activeFinding?.evidence.find((e) => e.provenance.doc_id === activeDocId && e.provenance.bbox);
  const evRight = activeFinding?.evidence.find((e) => e.provenance.doc_id === partnerDocId && e.provenance.bbox);

  return (
    <div className="relative flex-1 h-full flex flex-col bg-transparent overflow-hidden select-none">
      {/* CAD Workbench Bar: Displayed ONLY in 2D Blueprint Mode */}
      {viewMode === 'blueprint' && (
        <div className="h-11 liquid-glass border-b border-white/[0.08] px-3 flex items-center justify-between shrink-0 z-20 font-mono text-[11px] shadow-sm">
          {/* Left: Page Switcher & Dimensions */}
          <div className="flex items-center space-x-2">
            <button
              onClick={toggleSidebar}
              className={`px-2.5 py-1 rounded-lg border flex items-center space-x-1.5 transition-all ${
                sidebarOpen
                  ? 'bg-cyan-500/20 border-cyan-400/40 text-cyan-200 font-semibold'
                  : 'glass-btn text-slate-400 hover:text-white'
              }`}
              title="Toggle Package Sheets Sidebar"
            >
              <PanelLeft className="w-3.5 h-3.5 text-cyan-400" />
              <span>Sheets</span>
            </button>

            {totalPages > 1 && (
              <div className="flex items-center space-x-1 bg-black/40 border border-white/[0.1] rounded-lg px-2 py-0.5 text-slate-200">
                <button
                  onClick={() => setActivePage(Math.max(1, activePage - 1))}
                  disabled={activePage <= 1}
                  className="px-1 hover:text-cyan-300 disabled:opacity-40 transition-colors"
                  title="Previous Page"
                >
                  ◀
                </button>
                <span className="text-[10px] font-bold text-cyan-300">
                  {activePage} / {totalPages}
                </span>
                <button
                  onClick={() => setActivePage(Math.min(totalPages, activePage + 1))}
                  disabled={activePage >= totalPages}
                  className="px-1 hover:text-cyan-300 disabled:opacity-40 transition-colors"
                  title="Next Page"
                >
                  ▶
                </button>
              </div>
            )}

            <span className="text-[9px] text-slate-400 border border-white/[0.08] bg-black/30 px-2 py-0.5 rounded-lg">
              {Math.round(SHEET_WIDTH_PT)}×{Math.round(SHEET_HEIGHT_PT)}pt
            </span>
          </div>

          {/* Center: Tools (Split, Diff, OpenCV) */}
          <div className="flex items-center space-x-2">
            {runId && (
              <>
                <button
                  onClick={() => setSplitMode(splitMode === 'cross_sheet' ? 'none' : 'cross_sheet')}
                  className={`px-2.5 py-1 rounded-lg border flex items-center space-x-1.5 transition-all ${
                    splitMode === 'cross_sheet'
                      ? 'bg-cyan-500/25 border-cyan-400 text-cyan-100 font-bold shadow-[0_0_12px_rgba(0,210,238,0.2)]'
                      : 'glass-btn border-white/[0.08] text-slate-300 hover:text-white'
                  }`}
                  title="Compare active sheet side-by-side with Schedule/Register"
                >
                  <Columns className="w-3 h-3 text-cyan-400" />
                  <span>Split Docs</span>
                </button>

                {lastFixResult && (
                  <button
                    onClick={() => setSplitMode(splitMode === 'before_after' ? 'none' : 'before_after')}
                    className={`px-2.5 py-1 rounded-lg border flex items-center space-x-1.5 transition-all ${
                      splitMode === 'before_after'
                        ? 'bg-emerald-500/25 border-emerald-400 text-emerald-100 font-bold shadow-[0_0_12px_rgba(16,185,129,0.25)]'
                        : 'glass-btn border-emerald-500/30 text-emerald-300 hover:bg-emerald-500/15'
                    }`}
                  >
                    <Sparkles className="w-3 h-3 text-emerald-400" />
                    <span>Before ↔ Auto-Fix</span>
                  </button>
                )}

                <select
                  value={opticalDiffMode}
                  onChange={(e) => setOpticalDiffMode(e.target.value as 'none' | 'difference' | 'blink')}
                  className="glass-input rounded-lg px-2 py-0.5 text-slate-200 text-[10px]"
                  title="Optical Visual Diff (mix-blend-mode: difference or Blink)"
                >
                  <option value="none">Optical: Normal</option>
                  <option value="difference">Optical: Diff Blend</option>
                  <option value="blink">Optical: Blink ({blinkSpeedMs}ms)</option>
                </select>

                <select
                  value={preprocessMethod}
                  onChange={(e) => setPreprocessMethod(e.target.value)}
                  className="glass-input rounded-lg px-2 py-0.5 text-slate-200 text-[10px]"
                  title="OpenCV Preprocessing Filter"
                >
                  <option value="none">CV: Original</option>
                  <option value="otsu">CV: Otsu Binary</option>
                  <option value="clahe">CV: CLAHE Contrast</option>
                  <option value="adaptive">CV: Adaptive Thresh</option>
                </select>
              </>
            )}
          </div>

          {/* Right: Toggle Inspector */}
          <div className="flex items-center space-x-2">
            <button
              onClick={toggleInspector}
              className={`px-2.5 py-1 rounded-lg border flex items-center space-x-1.5 transition-all ${
                inspectorOpen
                  ? 'bg-cyan-500/20 border-cyan-400/40 text-cyan-200 font-semibold'
                  : 'glass-btn text-slate-400 hover:text-white'
              }`}
              title="Toggle Findings Inspector Panel"
            >
              <PanelRight className="w-3.5 h-3.5 text-cyan-400" />
              <span>Inspector</span>
            </button>
          </div>
        </div>
      )}

      {/* Mode Switch Router */}
      {['building3d', 'docs', 'graph', 'takeoff', 'forensics', 'sql'].includes(viewMode) && (
        <div className="h-10 bg-[#0f1623] border-b border-white/[0.1] px-4 flex items-center justify-between shrink-0 text-xs font-mono">
          <div className="flex items-center space-x-3">
            <button
              onClick={() => setViewMode('blueprint')}
              className="glass-btn px-2.5 py-1 rounded-md text-xs text-blue-200 flex items-center space-x-1.5 cursor-pointer"
            >
              <ArrowLeft className="w-3.5 h-3.5 text-blue-400" />
              <span>Back to Review</span>
            </button>
            <span className="text-[10px] px-2 py-0.5 rounded bg-slate-800 text-slate-300 border border-white/[0.1] uppercase font-semibold">
              {viewMode === 'building3d' ? '3D Coordination Twin' : 'Analytic / Diagnostic Insight'}
            </span>
          </div>
          <span className="text-[11px] text-slate-400">
            {runId ? `Active Run: ${runId}` : 'No active project run (Sample / Standby)'}
          </span>
        </div>
      )}

      {viewMode === 'building3d' && (
        <BuildingTwin3DView
          projectId={effectiveProjectId}
          runId={effectiveRunId}
          onOpenFindings={() => setViewMode('findings')}
        />
      )}
      {viewMode === 'sandbox' && (
        <LifecycleSandboxView
          projectId={effectiveProjectId}
          runId={effectiveRunId}
          initialPreset={runId ? 'active_run' : 'commercial_3storey'}
        />
      )}
      {viewMode === 'projects' && (
        <ProjectDashboard
          activeProjectId={activeProjectId}
          activeRunId={realFindingsRunId}
          onSelectProjectRun={(pid, rid) => {
            setActiveProjectId(pid);
            setActiveProjectRunId(rid);
          }}
          onOpenFindings={() => setViewMode('findings')}
        />
      )}
      {viewMode === 'findings' && (
        <FindingsWorkspace projectId={effectiveProjectId} runId={realFindingsRunId} />
      )}
      {viewMode === 'docs' && <DocumentViewer />}
      {viewMode === 'graph' && <KnowledgeGraphView />}
      {viewMode === 'takeoff' && <TakeoffCarbonRiskView />}
      {viewMode === 'forensics' && <ForensicsLabView />}
      {viewMode === 'sql' && <DuckDBLedgerView />}

      {/* Mode 1: Interactive Blueprint Canvas */}
      {viewMode === 'blueprint' && (
        <div
          ref={containerRef}
          onMouseDown={handleMouseDown}
          onMouseMove={handleMouseMove}
          onMouseUp={handleMouseUp}
          onWheel={handleWheel}
          className="relative flex-1 h-full bg-blueprint-grid overflow-hidden cursor-crosshair"
        >
          <CanvasControls />

          {/* Explainability Lens Layer Bar (Top Right of Canvas) */}
          {runId && (
            <div className="absolute top-4 right-4 z-20 flex flex-wrap items-center gap-1.5 liquid-glass-elevated border border-white/[0.12] rounded-2xl p-2 shadow-2xl text-[10px] font-mono">
              <span className="text-slate-400 px-1.5 flex items-center space-x-1 font-bold">
                <Layers className="w-3.5 h-3.5 text-cyan-400" />
                <span>AI Lens:</span>
              </span>
              <button
                onClick={() => toggleLayer('mismatches')}
                className={`px-2.5 py-1 rounded-xl border transition-all cursor-pointer font-bold ${
                  layers.mismatches
                    ? 'bg-rose-500/25 border-rose-500/50 text-rose-200 shadow-[0_0_8px_rgba(244,63,94,0.3)]'
                    : 'border-white/[0.08] text-slate-400 hover:text-slate-200 hover:bg-white/[0.05]'
                }`}
              >
                Mismatches ({findings.length})
              </button>
              <button
                onClick={() => toggleLayer('verified')}
                className={`px-2.5 py-1 rounded-xl border transition-all cursor-pointer font-bold ${
                  layers.verified
                    ? 'bg-emerald-500/25 border-emerald-500/50 text-emerald-200 shadow-[0_0_8px_rgba(16,185,129,0.3)]'
                    : 'border-white/[0.08] text-slate-400 hover:text-slate-200 hover:bg-white/[0.05]'
                }`}
              >
                Verified ({verifiedComps.length})
              </button>
              <button
                onClick={() => toggleLayer('unsure')}
                className={`px-2.5 py-1 rounded-xl border transition-all cursor-pointer font-bold ${
                  layers.unsure
                    ? 'bg-amber-500/25 border-amber-500/50 text-amber-200 shadow-[0_0_8px_rgba(245,158,11,0.3)]'
                    : 'border-white/[0.08] text-slate-400 hover:text-slate-200 hover:bg-white/[0.05]'
                }`}
              >
                Unsure ({ledgerCounts['unsure_abstained'] ?? 0})
              </button>
              <button
                onClick={() => toggleLayer('excluded')}
                className={`px-2.5 py-1 rounded-xl border transition-all cursor-pointer font-bold ${
                  layers.excluded
                    ? 'bg-slate-700/60 border-slate-500 text-slate-200 shadow-sm'
                    : 'border-white/[0.08] text-slate-400 hover:text-slate-200 hover:bg-white/[0.05]'
                }`}
                title="Show why distractors (L=...), boilerplate, and headers were skipped"
              >
                Excluded ({ledgerCounts['intentionally_excluded'] ?? 0})
              </button>
              <button
                onClick={() => toggleLayer('loops')}
                className={`px-2.5 py-1 rounded-xl border transition-all cursor-pointer font-bold ${
                  layers.loops
                    ? 'bg-purple-500/25 border-purple-500/50 text-purple-200 shadow-[0_0_8px_rgba(168,85,247,0.3)]'
                    : 'border-white/[0.08] text-slate-400 hover:text-slate-200 hover:bg-white/[0.05]'
                }`}
              >
                Loops ({docLoops.length})
              </button>
            </div>
          )}

          {/* Split-Screen Cross-Sheet or Before/After Comparison Mode */}
          {splitMode !== 'none' && sheetUrl ? (
            <div className="w-full h-full grid grid-cols-2 gap-4 p-4 pt-16 overflow-auto relative">
              <div className="liquid-glass-elevated border border-white/[0.12] rounded-2xl p-4 flex flex-col shadow-2xl">
                <div className="flex items-center justify-between text-xs font-mono mb-2.5">
                  <span className="text-cyan-300 font-bold">
                    {splitMode === 'before_after' ? `BEFORE (Immutable Original): ${lastFixResult?.original_doc_id}` : `LEFT VIEW: ${activeDocId}`}
                  </span>
                  <span className="text-[10px] text-slate-400 font-semibold bg-black/40 px-2 py-0.5 rounded-full border border-white/[0.08]">Original SHA-256 Locked</span>
                </div>
                <div className="relative bg-white rounded-xl overflow-hidden border border-slate-600 flex-1 flex items-center justify-center shadow-inner">
                  <img
                    src={
                      splitMode === 'before_after' && lastFixResult
                        ? apiClient.getSheetImageUrl(runId!, lastFixResult.original_doc_id)
                        : sheetUrl
                    }
                    alt="Original Sheet"
                    className="w-full h-auto object-contain"
                  />
                </div>
              </div>

              <div className="liquid-glass-elevated border border-emerald-500/40 rounded-2xl p-4 flex flex-col shadow-2xl">
                <div className="flex items-center justify-between text-xs font-mono mb-2.5">
                  <span className="text-emerald-300 font-bold">
                    {splitMode === 'before_after' && lastFixResult
                      ? `AFTER (Proposed Redraw + Rev Cloud): ${lastFixResult.patched_doc_id}`
                      : `RIGHT VIEW: ${partnerDocId || 'Select 2nd Document'}`}
                  </span>
                  <div className="flex items-center space-x-2">
                    {splitMode === 'before_after' && lastFixResult && (
                      <span className="text-[10px] bg-emerald-500/20 text-emerald-300 px-2.5 py-0.5 rounded-full border border-emerald-500/40 font-bold">
                        {lastFixResult.closed_loop_verification.after_findings_count} Residual · Verified
                      </span>
                    )}
                    {splitMode === 'before_after' && (
                      <button
                        onClick={() => {
                          setSplitMode('none');
                          setLastFixResult(null);
                        }}
                        className="text-[10px] bg-rose-500/20 hover:bg-rose-500/35 text-rose-200 px-2.5 py-0.5 rounded-full border border-rose-500/40 font-bold cursor-pointer transition-colors"
                      >
                        ✕ Exit Auto-Fix (Esc)
                      </button>
                    )}
                  </div>
                </div>
                <div className="relative bg-white rounded-xl overflow-hidden border border-slate-600 flex-1 flex items-center justify-center shadow-inner">
                  {partnerSheetUrl ? (
                    <img src={partnerSheetUrl} alt="Partner or Fixed Sheet" className="w-full h-auto object-contain" />
                  ) : (
                    <span className="text-slate-500 text-xs font-mono p-8">Upload 2+ documents to compare side-by-side</span>
                  )}
                </div>
              </div>

              {/* Animated Bezier Connector Spline when Cross-Sheet Evidence Exists */}
              {splitMode === 'cross_sheet' && evLeft?.provenance.bbox && evRight?.provenance.bbox && (
                <BezierConnector
                  start={{
                    x: Math.round(60 + (evLeft.provenance.bbox.x1 / SHEET_WIDTH_PT) * 380),
                    y: Math.round(110 + (evLeft.provenance.bbox.y1 / SHEET_HEIGHT_PT) * 340),
                  }}
                  end={{
                    x: Math.round(520 + (evRight.provenance.bbox.x1 / SHEET_WIDTH_PT) * 380),
                    y: Math.round(110 + (evRight.provenance.bbox.y1 / SHEET_HEIGHT_PT) * 340),
                  }}
                />
              )}
            </div>
          ) : (
            /* Single Viewport with Smooth Spring Pan/Zoom + Optical Diff + SVG CAD Annotations */
            <div
              style={{
                transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
                transformOrigin: '0 0',
                transition: isDragging ? 'none' : 'transform 0.22s cubic-bezier(0.22, 1, 0.36, 1)',
              }}
              className="absolute inset-0 w-full h-full"
            >
              {sheetUrl ? (
                <div className="relative inline-block m-12 shadow-2xl border border-slate-700/60 bg-white">
                  <img
                    src={
                      opticalDiffMode === 'blink' && blinkState === 'B' && partnerSheetUrl
                        ? partnerSheetUrl
                        : sheetUrl
                    }
                    alt="Blueprint Sheet"
                    className="max-w-none block select-none pointer-events-none"
                    style={{ width: '1200px' }}
                  />

                  {/* Optical Difference Overlay Layer when enabled */}
                  {opticalDiffMode === 'difference' && partnerSheetUrl && (
                    <img
                      src={partnerSheetUrl}
                      alt="Difference Overlay"
                      className="max-w-none block select-none pointer-events-none absolute inset-0"
                      style={{ width: '1200px', mixBlendMode: 'difference', opacity: 0.9 }}
                    />
                  )}

                  <CADAnnotationOverlay
                    sheetWidthPt={SHEET_WIDTH_PT}
                    sheetHeightPt={SHEET_HEIGHT_PT}
                    activeDocId={activeDocId}
                    activePage={activePage}
                    findings={findings}
                    selectedFindingId={selectedFindingId}
                    verifiedComps={verifiedComps}
                    docLoops={docLoops}
                    docDecisions={docDecisions}
                    layers={layers}
                    onSelectFinding={(id) => {
                      selectFinding(id);
                      setInspectedComp(null);
                    }}
                    onSelectComp={(c) => setInspectedComp(c)}
                    onSelectDecision={(rd) => setInspectedDecision(rd)}
                    onHoverBox={(b) => setHoveredBox(b)}
                  />
                </div>
              ) : (
                <div className="flex items-center justify-center h-full p-6">
                  <div className="liquid-glass-elevated border border-white/[0.12] rounded-2xl p-8 max-w-md text-center space-y-4 shadow-2xl">
                    <div className="w-12 h-12 mx-auto rounded-2xl bg-cyan-500/15 border border-cyan-400/35 flex items-center justify-center text-cyan-300">
                      <FileText className="w-6 h-6" />
                    </div>
                    <div className="space-y-1">
                      <h3 className="text-sm font-bold text-white font-display">2D Blueprint Studio Ready</h3>
                      <p className="text-xs text-slate-400 font-mono leading-relaxed">
                        Upload `.pdf` or `.dxf` drawings in the left Package Sheets panel, or launch the Guided Demo package.
                      </p>
                    </div>
                    <div className="flex items-center justify-center gap-2.5 pt-1 font-mono text-xs">
                      <button
                        onClick={() => void useProjectStore.getState().loadDemoBlueprint('dimension_conflict')}
                        className="glass-btn-primary px-4 py-2 rounded-xl font-bold cursor-pointer"
                      >
                        Run Guided Demo
                      </button>
                      <button
                        onClick={() => setViewMode('building3d')}
                        className="glass-btn px-4 py-2 rounded-xl text-cyan-200 cursor-pointer"
                      >
                        Open 3D Twin
                      </button>
                    </div>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* Clean Verified Member Dossier Popover (Clicking ANY Beam!) */}
          {inspectedComp && (
            <div className="absolute bottom-4 left-4 z-40 w-80 bg-[#0A0E1A]/95 border border-emerald-500/70 rounded-lg p-3.5 shadow-2xl font-mono text-xs space-y-2.5">
              <div className="flex items-center justify-between border-b border-slate-800 pb-1.5">
                <span className="text-emerald-300 font-bold flex items-center space-x-1.5">
                  <CheckCircle2 className="w-4 h-4" />
                  <span>{inspectedComp.component_id} · Verified Match</span>
                </span>
                <button onClick={() => setInspectedComp(null)} className="text-slate-400 hover:text-white">
                  <X className="w-4 h-4" />
                </button>
              </div>
              {inspectedComp.drawing_width_mm && inspectedComp.drawing_depth_mm && (
                <StructuralCrossSectionSvg
                  componentId={inspectedComp.component_id}
                  drawW={inspectedComp.drawing_width_mm}
                  drawD={inspectedComp.drawing_depth_mm}
                  schedW={inspectedComp.schedule_width_mm}
                  schedD={inspectedComp.schedule_depth_mm}
                />
              )}
              <div className="grid grid-cols-3 gap-1.5 text-[10px] bg-[#050811] p-2 rounded border border-slate-800 text-center">
                <div>
                  <span className="text-slate-500 block">Vol</span>
                  <span className="text-white font-bold">{inspectedComp.drawing_volume_m3} m³</span>
                </div>
                <div>
                  <span className="text-slate-500 block">Cost</span>
                  <span className="text-emerald-300 font-bold">${inspectedComp.drawing_cost_usd}</span>
                </div>
                <div>
                  <span className="text-slate-500 block">CO2e</span>
                  <span className="text-cyan-300 font-bold">{inspectedComp.drawing_co2_kg} kg</span>
                </div>
              </div>
            </div>
          )}

          {/* Region Decision Reason Toast when clicking Unsure / Excluded token */}
          {inspectedDecision && (
            <div className="absolute bottom-4 right-4 z-40 w-96 bg-[#0A0E1A]/95 border border-amber-500/60 rounded-lg p-3 shadow-2xl font-mono text-xs">
              <div className="flex items-center justify-between mb-1">
                <span className="text-amber-300 font-bold flex items-center space-x-1.5">
                  <Info className="w-3.5 h-3.5" />
                  <span>{inspectedDecision.status.toUpperCase()} · "{inspectedDecision.text}"</span>
                </span>
                <button onClick={() => setInspectedDecision(null)} className="text-slate-400 hover:text-white">
                  <X className="w-3.5 h-3.5" />
                </button>
              </div>
              <p className="text-[11px] text-slate-300 font-sans leading-relaxed">{inspectedDecision.reason}</p>
            </div>
          )}

          {/* 2.5x Loupe Tool when active */}
          {activeTool === 'loupe' && sheetUrl && splitMode === 'none' && (
            <InteractiveLoupe
              x={mousePos.x}
              y={mousePos.y}
              sheetLocalX={(mousePos.x - pan.x) / zoom - 48}
              sheetLocalY={(mousePos.y - pan.y) / zoom - 48}
              sheetWidthPt={SHEET_WIDTH_PT}
              sheetHeightPt={SHEET_HEIGHT_PT}
              imageUrl={sheetUrl}
            />
          )}

          {/* Scale Ruler Caliper when active */}
          {activeTool === 'caliper' && (
            <ScaleRulerCaliper
              points={caliperPoints}
              zoom={zoom}
              sheetWidthPt={SHEET_WIDTH_PT}
              sheetHeightPt={SHEET_HEIGHT_PT}
            />
          )}

          {/* Collapsible Bird's-Eye Minimap */}
          {sheetUrl && splitMode === 'none' && (
            <Minimap
              sheetUrl={sheetUrl}
              sheetWidthPt={SHEET_WIDTH_PT}
              sheetHeightPt={SHEET_HEIGHT_PT}
              zoom={zoom}
              pan={pan}
              containerWidth={containerRef.current?.clientWidth || 900}
              containerHeight={containerRef.current?.clientHeight || 600}
              onJumpTo={(nextPan) => setPan(nextPan)}
            />
          )}
        </div>
      )}
    </div>
  );
};
