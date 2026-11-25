import React, { useEffect, useState } from 'react';
import { Group, Panel, Separator } from 'react-resizable-panels';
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

export const App: React.FC = () => {
  const [selectedFindingForDetail, setSelectedFindingForDetail] = useState<Finding | null>(null);
  const [isRFIStudioOpen, setIsRFIStudioOpen] = useState(false);
  const [isHoldoutModalOpen, setIsHoldoutModalOpen] = useState(false);
  const [isSettingsOpen, setIsSettingsOpen] = useState(false);

  useEffect(() => {
    void useProviderStore.getState().syncFromVault();
  }, []);

  return (
    <div className="flex flex-col h-screen w-screen overflow-hidden bg-[#070A14] text-slate-100">
      <Toaster position="bottom-right" richColors theme="dark" />
      <CommandPalette onOpenSettings={() => setIsSettingsOpen(true)} />

      <HeaderHUD
        onOpenSettings={() => setIsSettingsOpen(true)}
        onOpenHoldout={() => setIsHoldoutModalOpen(true)}
      />

      <Group orientation="horizontal" className="flex-1 overflow-hidden">
        <Panel defaultSize="18%" minSize="14%" maxSize="28%">
          <SidebarNav />
        </Panel>
        <Separator className="w-1 bg-slate-800/80 hover:bg-cyan-500/60 transition-colors cursor-col-resize" />
        <Panel defaultSize="56%" minSize="35%">
          <BlueprintCanvas />
        </Panel>
        <Separator className="w-1 bg-slate-800/80 hover:bg-cyan-500/60 transition-colors cursor-col-resize" />
        <Panel defaultSize="26%" minSize="18%" maxSize="42%">
          <InspectorPanel
            onOpenDetail={(finding) => setSelectedFindingForDetail(finding)}
            onOpenRFI={() => setIsRFIStudioOpen(true)}
          />
        </Panel>
      </Group>

      <TelemetryDock />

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
