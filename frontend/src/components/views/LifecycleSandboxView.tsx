import React, { useEffect, useMemo, useRef, useState } from 'react';
import * as THREE from 'three';
import {
  Play,
  Pause,
  RotateCcw,
  Plus,
  CheckCircle2,
  AlertTriangle,
  ShieldAlert,
  Layers,
  FlaskConical,
  Sparkles,
  Check,
  XCircle,
} from 'lucide-react';
import { toast } from 'sonner';
import { projectApi } from '../../services/projectApi';
import { BuildingComponent3D, BuildingModel3D } from '../../types/project';

interface SandboxFaultInjection {
  fault_id: string;
  stage: 2 | 3 | 4 | 5;
  component_id: string;
  fault_type:
    | 'dimension_conflict'
    | 'material_downgrade'
    | 'omitted_from_schedule'
    | 'unclouded_revision'
    | 'site_tolerance_drift';
  title: string;
  description: string;
  proposed_material?: string;
  proposed_depth_mm?: number;
  rework_exposure_usd: number;
  carbon_delta_kg: number;
  resolved: boolean;
}

interface SandboxStageComponentState {
  component_id: string;
  visual_state: 'normal' | 'added' | 'defect' | 'impacted' | 'not_built_yet' | 'resolved';
  active_material: string;
  material_category: string;
  material_visual: { color?: number; roughness?: number; metalness?: number; opacity?: number };
  stage_note: string;
  has_defect: boolean;
  is_impacted: boolean;
}

interface SandboxStageEvent {
  event_id: string;
  component_id: string;
  fault_type: string;
  severity: 'low' | 'medium' | 'high' | 'critical';
  title: string;
  detail: string;
  impacted_components: string[];
  rework_exposure_usd: number;
  carbon_delta_kg: number;
  resolved: boolean;
}

interface LifecycleStageSnapshot {
  stage: number;
  key: string;
  label: string;
  subtitle: string;
  narrative: string;
  active_inconsistencies_count: number;
  resolved_count: number;
  impacted_components_count: number;
  cumulative_rework_exposure_usd: number;
  cumulative_carbon_delta_kg: number;
  baseline_boq_cost_usd: number;
  handover_status: 'IN_PROGRESS' | 'BLOCKED' | 'CONDITIONAL' | 'READY';
  component_states: Record<string, SandboxStageComponentState>;
  events: SandboxStageEvent[];
}

interface LifecycleSimulationResult {
  project_id: string;
  run_id: string;
  preset: string;
  building_name: string;
  base_model: BuildingModel3D;
  faults: SandboxFaultInjection[];
  stages: LifecycleStageSnapshot[];
  disclaimer: string;
}

interface LifecycleSandboxViewProps {
  projectId: string;
  runId: string;
  initialPreset?: 'commercial_3storey' | 'duplex_ifc' | 'active_run';
}

export const LifecycleSandboxView: React.FC<LifecycleSandboxViewProps> = ({
  projectId,
  runId,
  initialPreset = 'commercial_3storey',
}) => {
  const mountRef = useRef<HTMLDivElement>(null);
  const meshMapRef = useRef<Map<string, THREE.Mesh>>(new Map());

  const [preset, setPreset] = useState<'commercial_3storey' | 'duplex_ifc' | 'active_run'>(initialPreset);
  const [simData, setSimData] = useState<LifecycleSimulationResult | null>(null);
  const [loading, setLoading] = useState(false);

  const [activeStage, setActiveStage] = useState<number>(1);
  const [isPlaying, setIsPlaying] = useState<boolean>(false);
  const [explodeFactor, setExplodeFactor] = useState<number>(0);
  const [selectedCompId, setSelectedCompId] = useState<string | null>(null);

  // Fault Injector UI state
  const [injectorOpen, setInjectorOpen] = useState(false);
  const [newCompId, setNewCompId] = useState('B107');
  const [newFaultType, setNewFaultType] = useState<SandboxFaultInjection['fault_type']>('material_downgrade');
  const [newFaultStage, setNewFaultStage] = useState<2 | 3 | 4>(4);
  const [newProposedMaterial, setNewProposedMaterial] = useState('M20');

  const runSimulation = async (
    nextPreset = preset,
    customFaults?: SandboxFaultInjection[],
    resolveAll = false
  ) => {
    setLoading(true);
    try {
      const res: LifecycleSimulationResult = await projectApi.runLifecycleSandbox(projectId, runId, {
        preset: nextPreset,
        faults: customFaults,
        resolve_all: resolveAll,
      });
      setSimData(res);
      if (res.base_model.components.length > 0 && !selectedCompId) {
        const firstBeam = res.base_model.components.find((c) => c.type === 'beam') || res.base_model.components[0];
        setSelectedCompId(firstBeam.id);
        setNewCompId(firstBeam.id);
      }
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Failed to run lifecycle sandbox');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void runSimulation(preset);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId, runId, preset]);

  // Auto-play timeline timer
  useEffect(() => {
    if (!isPlaying) return;
    const timer = setInterval(() => {
      setActiveStage((prev) => {
        if (prev >= 5) {
          setIsPlaying(false);
          return 5;
        }
        return prev + 1;
      });
    }, 1800);
    return () => clearInterval(timer);
  }, [isPlaying]);

  const currentSnapshot = useMemo(() => {
    if (!simData) return null;
    return simData.stages.find((s) => s.stage === activeStage) || simData.stages[0] || null;
  }, [simData, activeStage]);

  const selectedComp: BuildingComponent3D | null = useMemo(() => {
    if (!simData || !selectedCompId) return null;
    return simData.base_model.components.find((c) => c.id === selectedCompId) || null;
  }, [simData, selectedCompId]);

  // Build Three.js Scene when base_model changes
  useEffect(() => {
    if (!mountRef.current || !simData) return;

    const width = mountRef.current.clientWidth || 800;
    const height = mountRef.current.clientHeight || 600;

    const scene = new THREE.Scene();
    scene.background = null;

    const grid = new THREE.GridHelper(32, 32, 0x0ea5e9, 0x1e293b);
    grid.position.y = -0.15;
    (grid.material as THREE.Material).transparent = true;
    (grid.material as THREE.Material).opacity = 0.3;
    scene.add(grid);

    const ambient = new THREE.AmbientLight(0xffffff, 0.9);
    scene.add(ambient);

    const dirLight1 = new THREE.DirectionalLight(0x38bdf8, 1.3);
    dirLight1.position.set(16, 26, 18);
    scene.add(dirLight1);

    const dirLight2 = new THREE.DirectionalLight(0xf59e0b, 0.45);
    dirLight2.position.set(-18, 12, -16);
    scene.add(dirLight2);

    const camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 1000);
    camera.position.set(18, 16, 24);
    camera.lookAt(0, 3.5, 0);

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    renderer.setSize(width, height);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    mountRef.current.innerHTML = '';
    mountRef.current.appendChild(renderer.domElement);

    meshMapRef.current.clear();

    simData.base_model.components.forEach((c) => {
      const geo = new THREE.BoxGeometry(c.width, c.height, c.depth);
      const mat = new THREE.MeshStandardMaterial({
        color: c.material_visual?.color ?? 0x94a3b8,
        transparent: true,
        opacity: c.material_visual?.opacity ?? 0.85,
        roughness: c.material_visual?.roughness ?? 0.7,
        metalness: c.material_visual?.metalness ?? 0.1,
      });

      const mesh = new THREE.Mesh(geo, mat);
      mesh.position.set(c.x, c.y, c.z);
      if (c.rotation_y) mesh.rotation.y = c.rotation_y;

      const edges = new THREE.EdgesGeometry(geo);
      const lineMat = new THREE.LineBasicMaterial({ color: 0x38bdf8 });
      mesh.add(new THREE.LineSegments(edges, lineMat));

      mesh.userData = { componentId: c.id, base_y: c.y, floor_level: c.floor_level };
      scene.add(mesh);
      meshMapRef.current.set(c.id, mesh);
    });

    let isDragging = false;
    let prevMouse = { x: 0, y: 0 };
    const spherical = new THREE.Spherical(36, Math.PI / 3.2, Math.PI / 4.2);

    const onMouseDown = (e: MouseEvent) => {
      isDragging = true;
      prevMouse = { x: e.clientX, y: e.clientY };
    };
    const onMouseMove = (e: MouseEvent) => {
      if (!isDragging) return;
      const dx = e.clientX - prevMouse.x;
      const dy = e.clientY - prevMouse.y;
      prevMouse = { x: e.clientX, y: e.clientY };
      spherical.theta -= dx * 0.008;
      spherical.phi = Math.max(0.1, Math.min(Math.PI / 2 - 0.05, spherical.phi - dy * 0.008));
      camera.position.setFromSpherical(spherical);
      camera.lookAt(0, 3.5, 0);
    };
    const onMouseUp = () => {
      isDragging = false;
    };
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      spherical.radius = Math.max(8, Math.min(80, spherical.radius + e.deltaY * 0.035));
      camera.position.setFromSpherical(spherical);
      camera.lookAt(0, 3.5, 0);
    };

    const raycaster = new THREE.Raycaster();
    const mouse = new THREE.Vector2();
    const onClick = (e: MouseEvent) => {
      if (!mountRef.current) return;
      const rect = mountRef.current.getBoundingClientRect();
      mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      mouse.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
      raycaster.setFromCamera(mouse, camera);
      const meshes = Array.from(meshMapRef.current.values());
      const hits = raycaster.intersectObjects(meshes, false);
      if (hits.length > 0) {
        const hitId = hits[0].object.userData.componentId;
        if (hitId) setSelectedCompId(hitId);
      }
    };

    const dom = renderer.domElement;
    dom.addEventListener('mousedown', onMouseDown);
    window.addEventListener('mousemove', onMouseMove);
    window.addEventListener('mouseup', onMouseUp);
    dom.addEventListener('wheel', onWheel);
    dom.addEventListener('click', onClick);

    let animId = 0;
    const animate = () => {
      animId = requestAnimationFrame(animate);
      renderer.render(scene, camera);
    };
    animate();

    const handleResize = () => {
      if (!mountRef.current) return;
      const w = mountRef.current.clientWidth;
      const h = mountRef.current.clientHeight;
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setSize(w, h);
    };
    window.addEventListener('resize', handleResize);

    return () => {
      cancelAnimationFrame(animId);
      dom.removeEventListener('mousedown', onMouseDown);
      window.removeEventListener('mousemove', onMouseMove);
      window.removeEventListener('mouseup', onMouseUp);
      dom.removeEventListener('wheel', onWheel);
      dom.removeEventListener('click', onClick);
      window.removeEventListener('resize', handleResize);
      renderer.dispose();
    };
  }, [simData]);

  // Update Three.js materials & vertical explode dynamically on stage/selection/explode change
  useEffect(() => {
    if (!simData || !currentSnapshot) return;

    meshMapRef.current.forEach((mesh, id) => {
      const comp = simData.base_model.components.find((c) => c.id === id);
      if (!comp) return;

      mesh.position.y = comp.y + comp.floor_level * explodeFactor * 3.8;

      const mat = mesh.material as THREE.MeshStandardMaterial;
      const state = currentSnapshot.component_states[id];
      const isSelected = selectedCompId === id;

      if (isSelected) {
        mat.color.setHex(0x38bdf8);
        mat.opacity = 1.0;
        return;
      }

      if (!state) return;

      if (state.visual_state === 'defect') {
        mat.color.setHex(0xef4444);
        mat.opacity = 0.96;
      } else if (state.visual_state === 'added') {
        mat.color.setHex(0x10b981);
        mat.opacity = 0.95;
      } else if (state.visual_state === 'impacted') {
        mat.color.setHex(0xa855f7);
        mat.opacity = 0.9;
      } else if (state.visual_state === 'resolved') {
        mat.color.setHex(0x22c55e);
        mat.opacity = 0.92;
      } else if (state.visual_state === 'not_built_yet') {
        mat.color.setHex(0x1e293b);
        mat.opacity = 0.1;
      } else {
        const baseColor = state.material_visual?.color ?? comp.material_visual?.color ?? 0x94a3b8;
        const baseOpacity = state.material_visual?.opacity ?? comp.material_visual?.opacity ?? 0.85;
        mat.color.setHex(baseColor);
        mat.opacity = baseOpacity;
        mat.roughness = state.material_visual?.roughness ?? 0.7;
        mat.metalness = state.material_visual?.metalness ?? 0.1;
      }
    });
  }, [simData, currentSnapshot, selectedCompId, explodeFactor]);

  const handleToggleResolveFault = async (faultId: string) => {
    if (!simData) return;
    const updated = simData.faults.map((f) =>
      f.fault_id === faultId ? { ...f, resolved: !f.resolved } : f
    );
    await runSimulation(preset, updated, false);
  };

  const handleInjectFault = async () => {
    if (!simData) return;
    const exists = simData.base_model.components.some((c) => c.id === newCompId);
    if (!exists) {
      toast.error(`Component ${newCompId} is not present in the active model.`);
      return;
    }
    const newFault: SandboxFaultInjection = {
      fault_id: `FLT-USER-${Date.now().toString().slice(-4)}`,
      stage: newFaultStage,
      component_id: newCompId,
      fault_type: newFaultType,
      title: `${newCompId}: Custom ${newFaultType.replace(/_/g, ' ')}`,
      description:
        newFaultType === 'material_downgrade'
          ? `Injected sandbox material substitution to ${newProposedMaterial}.`
          : `Injected sandbox ${newFaultType.replace(/_/g, ' ')} on ${newCompId}.`,
      proposed_material: newFaultType === 'material_downgrade' ? newProposedMaterial : undefined,
      rework_exposure_usd: newFaultType === 'material_downgrade' ? 3200 : 1850,
      carbon_delta_kg: newFaultType === 'material_downgrade' ? -120 : 95,
      resolved: false,
    };
    const updated = [...simData.faults, newFault];
    setInjectorOpen(false);
    setActiveStage(newFaultStage);
    await runSimulation(preset, updated, false);
    toast.success(`Injected inconsistency on ${newCompId} at Stage ${newFaultStage}`);
  };

  const handoverBadgeClass =
    currentSnapshot?.handover_status === 'READY'
      ? 'bg-emerald-500/20 border-emerald-400/50 text-emerald-300'
      : currentSnapshot?.handover_status === 'BLOCKED'
      ? 'bg-rose-500/20 border-rose-400/50 text-rose-300'
      : currentSnapshot?.handover_status === 'CONDITIONAL'
      ? 'bg-amber-500/20 border-amber-400/50 text-amber-300'
      : 'bg-cyan-500/20 border-cyan-400/50 text-cyan-300';

  return (
    <div className="flex-1 flex flex-col h-full bg-transparent overflow-hidden font-sans select-none">
      {/* Top Sandbox Toolbar */}
      <div className="h-14 liquid-glass border-b border-white/[0.12] px-4 flex items-center justify-between z-10 shrink-0 font-mono text-xs">
        <div className="flex items-center space-x-3">
          <div className="flex items-center space-x-2 px-3 py-1.5 rounded-lg bg-blue-500/15 border border-blue-400/40 text-blue-200 font-semibold">
            <FlaskConical className="w-3.5 h-3.5 text-blue-300" />
            <span>Project Delivery Sandbox (Stages 1–5)</span>
          </div>

          <select
            value={preset}
            onChange={(e) => {
              setSelectedCompId(null);
              setPreset(e.target.value as 'commercial_3storey' | 'duplex_ifc' | 'active_run');
            }}
            className="glass-input rounded-xl px-3 py-1.5 text-xs text-slate-200 cursor-pointer"
            title="Select Building Structure Preset"
          >
            <option value="commercial_3storey">Preset: 3-Storey Commercial Frame</option>
            <option value="duplex_ifc">Preset: buildingSMART Duplex IFC</option>
            <option value="active_run">Preset: Active Project Run</option>
          </select>

          <button
            onClick={() => setInjectorOpen(!injectorOpen)}
            className="glass-btn px-3 py-1.5 rounded-xl text-xs font-bold text-amber-300 border-amber-400/40 flex items-center space-x-1.5 cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>Inject Inconsistency</span>
          </button>
        </div>

        <div className="flex items-center space-x-3">
          <div className="flex items-center space-x-2 liquid-glass-subtle border border-white/[0.1] px-3 py-1.5 rounded-xl">
            <Layers className="w-3.5 h-3.5 text-cyan-400" />
            <span className="text-[10px] text-slate-300 font-bold">Explode:</span>
            <input
              type="range"
              min="0"
              max="1"
              step="0.05"
              value={explodeFactor}
              onChange={(e) => setExplodeFactor(parseFloat(e.target.value))}
              className="w-20 accent-cyan-400 cursor-pointer"
            />
          </div>

          <button
            onClick={() => void runSimulation(preset, simData?.faults, true)}
            className="glass-btn px-3 py-1.5 rounded-lg text-xs font-semibold text-emerald-300 border-emerald-500/40 flex items-center space-x-1.5 cursor-pointer"
          >
            <CheckCircle2 className="w-3.5 h-3.5" />
            <span>Model All Mitigated</span>
          </button>

          <button
            onClick={() => {
              setActiveStage(1);
              setIsPlaying(false);
              void runSimulation(preset, undefined, false);
            }}
            className="glass-btn px-3 py-1.5 rounded-xl text-xs text-slate-300 flex items-center space-x-1.5 cursor-pointer"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            <span>Reset</span>
          </button>
        </div>
      </div>

      {/* Inline Fault Injector Bar */}
      {injectorOpen && simData && (
        <div className="liquid-glass-elevated border-b border-amber-500/30 px-4 py-2.5 flex flex-wrap items-center gap-3 text-xs font-mono z-10">
          <span className="text-amber-300 font-bold">New Sandbox Fault:</span>
          <select
            value={newCompId}
            onChange={(e) => setNewCompId(e.target.value)}
            className="glass-input rounded-lg px-2.5 py-1 text-white"
          >
            {simData.base_model.components.map((c) => (
              <option key={c.id} value={c.id}>
                {c.id} ({c.type})
              </option>
            ))}
          </select>
          <select
            value={newFaultType}
            onChange={(e) => setNewFaultType(e.target.value as SandboxFaultInjection['fault_type'])}
            className="glass-input rounded-lg px-2.5 py-1 text-white"
          >
            <option value="material_downgrade">Material Downgrade (Site Substitution)</option>
            <option value="dimension_conflict">Dimension Conflict (Drawing vs Schedule)</option>
            <option value="unclouded_revision">Unclouded Revision Change</option>
            <option value="omitted_from_schedule">Omitted from Schedule / BOQ</option>
            <option value="site_tolerance_drift">Site Tolerance Drift</option>
          </select>
          <select
            value={newFaultStage}
            onChange={(e) => setNewFaultStage(Number(e.target.value) as 2 | 3 | 4)}
            className="glass-input rounded-lg px-2.5 py-1 text-white"
          >
            <option value={2}>Appears at Stage 2 (Audit)</option>
            <option value={3}>Appears at Stage 3 (Rev B)</option>
            <option value={4}>Appears at Stage 4 (Site)</option>
          </select>
          {newFaultType === 'material_downgrade' && (
            <select
              value={newProposedMaterial}
              onChange={(e) => setNewProposedMaterial(e.target.value)}
              className="glass-input rounded-lg px-2.5 py-1 text-white"
            >
              <option value="M20">M20 Concrete</option>
              <option value="M25">M25 Concrete</option>
              <option value="Clay_Brick_Masonry">Clay Brick</option>
            </select>
          )}
          <button
            onClick={() => void handleInjectFault()}
            className="glass-btn-primary px-3 py-1 rounded-lg font-bold cursor-pointer"
          >
            Apply to Sandbox
          </button>
        </div>
      )}

      {/* Main Viewport + Right Telemetry Panel */}
      <div className="flex-1 min-h-0 grid grid-cols-1 lg:grid-cols-4 overflow-hidden relative">
        <div className="lg:col-span-3 relative h-full w-full cursor-grab active:cursor-grabbing">
          {loading && (
            <div className="absolute inset-0 z-20 flex items-center justify-center liquid-glass-elevated text-cyan-300 font-mono text-xs">
              Simulating End-to-End Building Lifecycle...
            </div>
          )}

          {/* Top Floating HUD */}
          {currentSnapshot && (
            <div className="absolute top-4 left-4 z-20 flex flex-wrap items-center gap-2">
              <div className="liquid-glass-elevated border border-white/[0.15] rounded-xl px-3.5 py-1.5 font-mono text-xs font-bold text-white shadow-lg">
                {currentSnapshot.label} · {currentSnapshot.subtitle}
              </div>
              <div className={`border rounded-xl px-3 py-1.5 font-mono text-[11px] font-bold shadow-lg ${handoverBadgeClass}`}>
                GATE: {currentSnapshot.handover_status}
              </div>
            </div>
          )}

          <div ref={mountRef} className="w-full h-full" />

          {/* Bottom-Left Color Legend */}
          <div className="absolute bottom-4 left-4 liquid-glass-elevated rounded-2xl p-3.5 text-[11px] font-mono pointer-events-none max-w-md shadow-2xl">
            <div className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-slate-300">
              <span className="flex items-center space-x-2">
                <span className="w-2.5 h-2.5 rounded bg-rose-500 inline-block" />
                <span>Active Inconsistency</span>
              </span>
              <span className="flex items-center space-x-2">
                <span className="w-2.5 h-2.5 rounded bg-purple-500 inline-block" />
                <span>Downstream Impact</span>
              </span>
              <span className="flex items-center space-x-2">
                <span className="w-2.5 h-2.5 rounded bg-emerald-500 inline-block" />
                <span>Added / Resolved</span>
              </span>
              <span className="flex items-center space-x-2">
                <span className="w-2.5 h-2.5 rounded bg-cyan-400 inline-block" />
                <span>Selected Member</span>
              </span>
            </div>
          </div>
        </div>

        {/* Right Scrollable Sandbox Panel */}
        <div className="liquid-glass border-l border-white/[0.08] p-4 pb-20 h-full min-h-0 max-h-full overflow-y-auto overscroll-contain space-y-4 select-text">
          {currentSnapshot && (
            <>
              <div>
                <span className="glass-badge bg-purple-500/20 border-purple-400/40 text-purple-300 font-mono">
                  STAGE {currentSnapshot.stage} OF 5
                </span>
                <h2 className="text-base font-bold text-white mt-2 font-mono">{currentSnapshot.subtitle}</h2>
                <p className="text-xs text-slate-300 mt-1 leading-relaxed">{currentSnapshot.narrative}</p>
              </div>

              {/* Stage KPIs */}
              <div className="grid grid-cols-2 gap-2 font-mono">
                <div className="liquid-glass-subtle p-2.5 rounded-xl border border-rose-500/30">
                  <div className="text-[10px] text-rose-400 uppercase font-bold">Inconsistencies</div>
                  <div className="text-lg font-bold text-white">{currentSnapshot.active_inconsistencies_count}</div>
                </div>
                <div className="liquid-glass-subtle p-2.5 rounded-xl border border-purple-500/30">
                  <div className="text-[10px] text-purple-400 uppercase font-bold">Impacted</div>
                  <div className="text-lg font-bold text-white">{currentSnapshot.impacted_components_count}</div>
                </div>
                <div className="liquid-glass-subtle p-2.5 rounded-xl border border-amber-500/30">
                  <div className="text-[10px] text-amber-400 uppercase font-bold">Rework Exp.</div>
                  <div className="text-sm font-bold text-rose-300">
                    ${currentSnapshot.cumulative_rework_exposure_usd.toLocaleString()}
                  </div>
                </div>
                <div className="liquid-glass-subtle p-2.5 rounded-xl border border-emerald-500/30">
                  <div className="text-[10px] text-emerald-400 uppercase font-bold">CO2e Delta</div>
                  <div className="text-sm font-bold text-white">
                    {currentSnapshot.cumulative_carbon_delta_kg > 0 ? '+' : ''}
                    {currentSnapshot.cumulative_carbon_delta_kg} kg
                  </div>
                </div>
              </div>

              {/* Stage Events / Inconsistencies */}
              <div className="space-y-2">
                <div className="text-[10px] font-mono uppercase text-slate-400 font-bold flex items-center space-x-1.5">
                  <ShieldAlert className="w-3.5 h-3.5 text-rose-400" />
                  <span>Lifecycle Inconsistencies ({currentSnapshot.events.length})</span>
                </div>
                {currentSnapshot.events.length === 0 ? (
                  <div className="liquid-glass-subtle p-3 rounded-xl text-xs text-emerald-300 font-mono flex items-center space-x-2">
                    <Sparkles className="w-4 h-4" />
                    <span>Zero inconsistencies detected at this baseline stage.</span>
                  </div>
                ) : (
                  currentSnapshot.events.map((ev) => (
                    <div
                      key={ev.event_id}
                      onClick={() => setSelectedCompId(ev.component_id)}
                      className={`p-3 rounded-xl border text-xs font-mono cursor-pointer transition-all space-y-1.5 ${
                        ev.resolved
                          ? 'bg-emerald-500/10 border-emerald-500/30'
                          : selectedCompId === ev.component_id
                          ? 'bg-rose-500/20 border-rose-400/60'
                          : 'liquid-glass-subtle hover:border-white/20'
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center space-x-1.5">
                          <span className="font-bold text-white">{ev.component_id}</span>
                          <span className={`text-[9px] px-1.5 py-0.5 rounded uppercase font-semibold border ${
                            ev.event_id.startsWith('FLT-USER')
                              ? 'bg-amber-500/15 text-amber-300 border-amber-500/35'
                              : 'bg-blue-500/15 text-blue-300 border-blue-500/35'
                          }`}>
                            {ev.event_id.startsWith('FLT-USER') ? 'Hypothesis' : 'Sourced'}
                          </span>
                        </div>
                        <button
                          onClick={(e) => {
                            e.stopPropagation();
                            void handleToggleResolveFault(ev.event_id);
                          }}
                          className={`px-2 py-0.5 rounded text-[10px] font-bold flex items-center space-x-1 cursor-pointer ${
                            ev.resolved
                              ? 'bg-emerald-500/25 text-emerald-200 border border-emerald-400/40'
                              : 'bg-slate-800 text-slate-300 hover:bg-emerald-600/30 border border-white/10'
                          }`}
                        >
                          {ev.resolved ? <Check className="w-3 h-3" /> : <XCircle className="w-3 h-3" />}
                          <span>{ev.resolved ? 'Resolved' : 'Mark Resolved'}</span>
                        </button>
                      </div>
                      <div className="text-[11px] font-semibold text-amber-200">{ev.title}</div>
                      <p className="text-[11px] text-slate-300 leading-relaxed">{ev.detail}</p>
                      {ev.impacted_components.length > 0 && (
                        <div className="text-[10px] text-purple-300">
                          Impacts: {ev.impacted_components.join(', ')}
                        </div>
                      )}
                    </div>
                  ))
                )}
              </div>

              {/* Selected Component Inspector */}
              {selectedComp && (
                <div className="liquid-glass-elevated p-3 rounded-xl text-xs font-mono space-y-1 border border-cyan-500/30">
                  <div className="text-[10px] text-cyan-400 font-bold uppercase">
                    Selected Member: {selectedComp.id}
                  </div>
                  <div className="text-slate-200">{selectedComp.label}</div>
                  <div className="text-[11px] text-slate-400">
                    Stage State: {currentSnapshot.component_states[selectedComp.id]?.stage_note}
                  </div>
                </div>
              )}

              <div className="text-[10px] text-slate-500 font-mono leading-relaxed pt-2 border-t border-white/[0.06]">
                {simData?.disclaimer}
              </div>
            </>
          )}
        </div>
      </div>

      {/* Bottom Interactive Timeline Scrubber */}
      <div className="h-16 liquid-glass border-t border-white/[0.12] px-4 flex items-center space-x-4 z-20 shrink-0 font-mono">
        <button
          onClick={() => {
            if (activeStage >= 5 && !isPlaying) setActiveStage(1);
            setIsPlaying(!isPlaying);
          }}
          className="glass-btn-primary px-4 py-2 rounded-xl text-xs font-bold flex items-center space-x-2 cursor-pointer shrink-0"
        >
          {isPlaying ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5 fill-current" />}
          <span>{isPlaying ? 'Pause' : 'Play Lifecycle'}</span>
        </button>

        <div className="flex-1 grid grid-cols-5 gap-2">
          {(simData?.stages || []).map((st) => {
            const isActive = st.stage === activeStage;
            return (
              <button
                key={st.key}
                onClick={() => {
                  setIsPlaying(false);
                  setActiveStage(st.stage);
                }}
                className={`px-3 py-1.5 rounded-xl border text-left transition-all cursor-pointer flex items-center justify-between ${
                  isActive
                    ? 'bg-cyan-500/25 border-cyan-400/70 text-white shadow-[0_0_12px_rgba(0,210,238,0.3)]'
                    : st.stage < activeStage
                    ? 'bg-white/[0.06] border-white/[0.12] text-slate-200'
                    : 'bg-transparent border-white/[0.06] text-slate-400 hover:bg-white/[0.04]'
                }`}
              >
                <span className="text-[11px] font-bold truncate">{st.label}</span>
                {st.active_inconsistencies_count > 0 && (
                  <span className="ml-1.5 px-1.5 py-0.5 rounded-full text-[9px] font-bold bg-rose-500/25 text-rose-300 border border-rose-400/40">
                    {st.active_inconsistencies_count}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
};
