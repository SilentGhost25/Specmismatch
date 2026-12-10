import React, { useEffect, useState } from 'react';
import { Toaster } from 'sonner';
import { HeaderHUD } from './components/layout/HeaderHUD';
import { SidebarNav } from './components/layout/SidebarNav';
import { TelemetryDock } from './components/layout/TelemetryDock';
import { CommandPalette } from './components/layout/CommandPalette';
import { BlueprintCanvas } from './components/canvas/BlueprintCanvas';
import { InspectorPanel } from './components/findings/InspectorPanel';
import { FindingDetailCard } from './components/findings/FindingDetailCard';
import { RFIStudioModal } from './components/rfi/RFIStudioModal';
import { HoldoutSandboxModal } from './components/dialogs/HoldoutSandboxModal';
import { ProviderSettingsDrawer } from './components/dialogs/ProviderSettingsDrawer';
import { BenchmarkComparatorModal } from './components/dialogs/BenchmarkComparatorModal';
import { ScanQualityAdvisoryModal } from './components/dialogs/ScanQualityAdvisoryModal';
import { CustomScenarioModal } from './components/dialogs/CustomScenarioModal';
import { RemediationStudioDrawer } from './components/findings/RemediationStudioDrawer';
import { Finding } from './types/blueprint';
import { useProviderStore } from './store/useProviderStore';
import { useSimulationStore } from './store/useSimulationStore';

export const App: React.FC = () => {
  const [selectedFindingForDetail, setSelectedFindingForDetail] = useState<Finding | null>(null);
  const [isRFIStudioOpen, setIsRFIStudioOpen] = useState(false);
  const [isHoldoutModalOpen, setIsHoldoutModalOpen] = useState(false);
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);

  const viewMode = useSimulationStore((s) => s.viewMode);
  const sidebarOpen = useSimulationStore((s) => s.sidebarOpen);
  const inspectorOpen = useSimulationStore((s) => s.inspectorOpen);

  useEffect(() => {
    void useProviderStore.getState().syncFromVault();
  }, []);

  const isBlueprintMode = viewMode === 'blueprint';

  return (
    <div className="relative flex flex-col h-screen w-screen overflow-hidden designer-canvas-base text-slate-100 select-none">
      {/* =========================================================================
          DESIGNER STUDIO ATMOSPHERIC LIGHTING & PRECISION MESH
          ========================================================================= */}
      <div className="fixed inset-0 pointer-events-none overflow-hidden z-0">
        {/* Layer 1: Precision CAD Dot Drafting Grid with Soft Radial Vignette Mask */}
        <div className="absolute inset-0 designer-grid-vignette opacity-80 pointer-events-none" />

        {/* Layer 2: Tactile Physical Micro-Grain Overlay */}
        <div className="absolute inset-0 designer-noise-overlay pointer-events-none" />

        {/* Layer 3: Top Overhead Atmospheric Cyan Key Beam */}
        <div
          className="absolute -top-24 left-1/2 -translate-x-1/2 w-[1100px] h-[450px] pointer-events-none"
          style={{
            background: 'radial-gradient(ellipse 65% 45% at 50% 0%, rgba(0, 210, 238, 0.17), transparent 75%)',
          }}
        />

        {/* Layer 4: Upper-Right Indigo/Violet Aurora Twilight Accent */}
        <div
          className="absolute top-10 right-0 w-[800px] h-[600px] pointer-events-none"
          style={{
            background: 'radial-gradient(ellipse 60% 50% at 85% 25%, rgba(99, 102, 241, 0.14), transparent 65%)',
          }}
        />

        {/* Layer 5: Lower-Left Architectural Horizon Ground Bounce (Teal/Sky) */}
        <div
          className="absolute -bottom-20 left-10 w-[900px] h-[500px] pointer-events-none"
          style={{
            background: 'radial-gradient(ellipse 70% 35% at 20% 95%, rgba(14, 165, 233, 0.12), transparent 70%)',
          }}
        />

        {/* Layer 6: Subtle Lower-Right Warm Spec Amber Accent */}
        <div
          className="absolute bottom-0 right-10 w-[600px] h-[350px] pointer-events-none"
          style={{
            background: 'radial-gradient(ellipse 50% 30% at 85% 90%, rgba(245, 158, 11, 0.05), transparent 65%)',
          }}
        />
      </div>

      <Toaster position="bottom-center" richColors theme="dark" />
      <CommandPalette onOpenSettings={() => setIsSettingsOpen(true)} />

      {/* Top Header HUD with Liquid Glass Segmented Mode Switch */}
      <HeaderHUD
        onOpenSettings={() => setIsSettingsOpen(true)}
        onOpenHoldout={() => setIsHoldoutModalOpen(true)}
      />

      {/* Main Workspace: Adaptively arranged depending on View Mode */}
      <main className="relative flex-1 flex overflow-hidden z-10 min-w-0 min-h-0">
        {isBlueprintMode ? (
          // In Blueprint Mode: Show Canvas with optional collapsible Package Sheets & Inspector
          <>
            {sidebarOpen && (
              <div className="w-64 lg:w-72 h-full shrink-0 border-r border-white/[0.08] liquid-glass animate-in slide-in-from-left-4 duration-200">
                <SidebarNav />
              </div>
            )}
            <div className="flex-1 h-full min-w-0">
              <BlueprintCanvas />
            </div>
            {inspectorOpen && (
              <div className="w-80 lg:w-96 h-full shrink-0 border-l border-white/[0.08] liquid-glass animate-in slide-in-from-right-4 duration-200">
                <InspectorPanel
                  onOpenDetail={(finding) => setSelectedFindingForDetail(finding)}
                  onOpenRFI={() => setIsRFIStudioOpen(true)}
                />
              </div>
            )}
          </>
        ) : (
          // In 3D Building Twin / Projects / Findings / Labs: Full expansive layout!
          <div className="flex-1 h-full w-full min-w-0">
            <BlueprintCanvas />
          </div>
        )}
      </main>

      {/* Bottom Telemetry Bar */}
      <TelemetryDock />

      {/* Modals & Overlays */}
      <FindingDetailCard
        finding={selectedFindingForDetail}
        onClose={() => setSelectedFindingForDetail(null)}
      />

      <RFIStudioModal
        isOpen={isRFIStudioOpen}
        onClose={() => setIsRFIStudioOpen(false)}
      />

      <HoldoutSandboxModal
        isOpen={isHoldoutModalOpen}
        onClose={() => setIsHoldoutModalOpen(false)}
      />

      <ProviderSettingsDrawer
        isOpen={isSettingsOpen}
        onClose={() => setIsSettingsOpen(false)}
      />

      <BenchmarkComparatorModal />
      <ScanQualityAdvisoryModal />
      <CustomScenarioModal />
      <RemediationStudioDrawer />
    </div>
  );
};

export default App;
