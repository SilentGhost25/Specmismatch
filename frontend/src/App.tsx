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
