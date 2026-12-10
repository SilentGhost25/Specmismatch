import React, { useEffect, useMemo, useRef, useState } from 'react';
import * as THREE from 'three';
import {
  Play,
  Pause,
  RotateCcw,
  Plus,
  CheckCircle2,
  ShieldAlert,
  Layers,
  FlaskConical,
  Sparkles,
  Check,
  XCircle,
  Table2,
  Eye,
  Box,
  Compass,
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

interface MetricRange {
  low: number;
  base: number;
  high: number;
  unit: string;
  basis: string;
  note: string;
}

interface ScenarioCheckpoint {
  year: 0 | 1 | 3 | 5 | 10;
  milestone_label: string;
  phase_type: 'delivery' | 'operations';
  unresolved_count: number;
  impacted_components_count: number;
  cost_exposure_usd: MetricRange;
  carbon_delta_kg: MetricRange;
  coordination_summary: string;
  component_states: Record<string, SandboxStageComponentState>;
  events: SandboxStageEvent[];
}

interface YearHorizonScenarioResult {
  scenario_id: string;
  scenario_name: string;
  project_id: string;
  run_id: string;
  preset: string;
  geometry_coverage: 'source_backed' | 'approximate_from_2d' | 'user_supplied' | 'unavailable';
  assumptions: Record<string, unknown>;
  base_model: BuildingModel3D;
  unresolved_path: ScenarioCheckpoint[];
  mitigated_path: ScenarioCheckpoint[];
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
  const cameraRef = useRef<THREE.PerspectiveCamera | null>(null);

  const [preset, setPreset] = useState<'commercial_3storey' | 'duplex_ifc' | 'active_run'>(initialPreset);
  const [timelineMode, setTimelineMode] = useState<'stages' | 'years'>('stages');
  const [viewMode3D, setViewMode3D] = useState<'cutaway' | 'exploded' | 'plan' | 'table'>('cutaway');
  const [impactedOnly, setImpactedOnly] = useState<boolean>(false);
  const [yearPath, setYearPath] = useState<'unresolved' | 'mitigated'>('unresolved');

  const [simData, setSimData] = useState<LifecycleSimulationResult | null>(null);
  const [yearData, setYearData] = useState<YearHorizonScenarioResult | null>(null);
  const [loading, setLoading] = useState(false);

  const [activeStage, setActiveStage] = useState<number>(1);
  const [activeYear, setActiveYear] = useState<0 | 1 | 3 | 5 | 10>(0);
  const [isPlaying, setIsPlaying] = useState<boolean>(false);
  const [explodeFactor, setExplodeFactor] = useState<number>(0);
  const [selectedCompId, setSelectedCompId] = useState<string | null>(null);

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
      const [stageRes, yrRes]: [LifecycleSimulationResult, YearHorizonScenarioResult] = await Promise.all([
        projectApi.runLifecycleSandbox(projectId, runId, {
          preset: nextPreset,
          faults: customFaults,
          resolve_all: resolveAll,
        }),
        projectApi.runYearHorizonScenario(projectId, runId, {
          preset: nextPreset,
          faults: customFaults as Array<Record<string, unknown>> | undefined,
        }),
      ]);
      setSimData(stageRes);
      setYearData(yrRes);
      if (stageRes.base_model.components.length > 0 && !selectedCompId) {
        const firstBeam =
          stageRes.base_model.components.find((c) => c.type === 'beam') || stageRes.base_model.components[0];
        setSelectedCompId(firstBeam.id);
        setNewCompId(firstBeam.id);
      }
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'Failed to run sandbox simulation');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void runSimulation(preset);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [projectId, runId, preset]);

  useEffect(() => {
    if (!isPlaying) return;
    const timer = setInterval(() => {
      if (timelineMode === 'stages') {
        setActiveStage((prev) => {
          if (prev >= 5) {
            setIsPlaying(false);
            return 5;
          }
          return prev + 1;
        });
      } else {
        const yrs: Array<0 | 1 | 3 | 5 | 10> = [0, 1, 3, 5, 10];
        setActiveYear((prev) => {
          const idx = yrs.indexOf(prev);
          if (idx >= yrs.length - 1) {
            setIsPlaying(false);
            return 10;
          }
          return yrs[idx + 1];
        });
      }
    }, 1800);
    return () => clearInterval(timer);
  }, [isPlaying, timelineMode]);

  const currentStageSnapshot = useMemo(() => {
    if (!simData) return null;
    return simData.stages.find((s) => s.stage === activeStage) || simData.stages[0] || null;
  }, [simData, activeStage]);

  const currentYearCheckpoint = useMemo(() => {
    if (!yearData) return null;
    const list = yearPath === 'unresolved' ? yearData.unresolved_path : yearData.mitigated_path;
    return list.find((c) => c.year === activeYear) || list[0] || null;
  }, [yearData, yearPath, activeYear]);

  const activeComponentStates = useMemo(() => {
    if (timelineMode === 'years' && currentYearCheckpoint) return currentYearCheckpoint.component_states;
    return currentStageSnapshot?.component_states || {};
  }, [timelineMode, currentYearCheckpoint, currentStageSnapshot]);

  const activeEvents = useMemo(() => {
    if (timelineMode === 'years' && currentYearCheckpoint) return currentYearCheckpoint.events;
    return currentStageSnapshot?.events || [];
  }, [timelineMode, currentYearCheckpoint, currentStageSnapshot]);

  const selectedComp: BuildingComponent3D | null = useMemo(() => {
    if (!simData || !selectedCompId) return null;
    return simData.base_model.components.find((c) => c.id === selectedCompId) || null;
  }, [simData, selectedCompId]);

  const handleResetCamera = () => {
    if (!cameraRef.current) return;
    if (viewMode3D === 'plan') {
      cameraRef.current.position.set(0, 34, 0.01);
    } else {
      cameraRef.current.position.set(18, 16, 24);
    }
    cameraRef.current.lookAt(0, 3.5, 0);
  };

  useEffect(() => {
    if (viewMode3D === 'exploded') {
      setExplodeFactor(0.55);
    } else if (viewMode3D === 'cutaway' || viewMode3D === 'plan') {
      setExplodeFactor(0);
    }
    handleResetCamera();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [viewMode3D]);

  // Build Three.js Scene when base_model or table mode switches
  useEffect(() => {
    if (!mountRef.current || !simData || viewMode3D === 'table') return;

    const width = mountRef.current.clientWidth || 800;
    const height = mountRef.current.clientHeight || 600;

    const scene = new THREE.Scene();
    scene.background = null;

    const grid = new THREE.GridHelper(32, 32, 0x3b82f6, 0x1e293b);
    grid.position.y = -0.15;
    (grid.material as THREE.Material).transparent = true;
    (grid.material as THREE.Material).opacity = 0.25;
    scene.add(grid);

    scene.add(new THREE.AmbientLight(0xffffff, 0.95));
    const dirLight1 = new THREE.DirectionalLight(0xe2e8f0, 1.15);
    dirLight1.position.set(16, 26, 18);
    scene.add(dirLight1);

    const camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 1000);
    if (viewMode3D === 'plan') {
      camera.position.set(0, 34, 0.01);
    } else {
      camera.position.set(18, 16, 24);
    }
    camera.lookAt(0, 3.5, 0);
    cameraRef.current = camera;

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
      const lineMat = new THREE.LineBasicMaterial({ color: 0x64748b });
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
      spherical.phi = Math.max(0.05, Math.min(Math.PI / 2 - 0.05, spherical.phi - dy * 0.008));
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
      const meshes = Array.from(meshMapRef.current.values()).filter((m) => m.visible);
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
  }, [simData, viewMode3D]);

  // Update Three.js materials, cutaway visibility & vertical explode dynamically
  useEffect(() => {
    if (!simData || viewMode3D === 'table') return;

    meshMapRef.current.forEach((mesh, id) => {
      const comp = simData.base_model.components.find((c) => c.id === id);
      if (!comp) return;

      mesh.position.y = comp.y + comp.floor_level * explodeFactor * 3.8;

      const mat = mesh.material as THREE.MeshStandardMaterial;
      const state = activeComponentStates[id];
      const isSelected = selectedCompId === id;

      // Cutaway mode hides front south glazing & dims roof to reveal interior structural frame
      const isCutawayFacade = viewMode3D === 'cutaway' && comp.material_category === 'glass' && comp.z > 0;
      const isAffected = state && (state.has_defect || state.is_impacted || state.visual_state === 'added');

      if (impactedOnly && !isAffected && !isSelected) {
        mesh.visible = false;
        return;
      }
      mesh.visible = !isCutawayFacade;

      if (isSelected) {
        mat.color.setHex(0x3b82f6);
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
        mat.opacity = 0.88;
      } else if (state.visual_state === 'resolved') {
        mat.color.setHex(0x10b981);
        mat.opacity = 0.9;
      } else if (state.visual_state === 'not_built_yet') {
        mat.color.setHex(0x1e293b);
        mat.opacity = 0.1;
      } else {
        const baseColor = state.material_visual?.color ?? comp.material_visual?.color ?? 0x94a3b8;
        const baseOpacity =
          viewMode3D === 'cutaway' && comp.type === 'slab'
            ? 0.28
            : state.material_visual?.opacity ?? comp.material_visual?.opacity ?? 0.85;
        mat.color.setHex(baseColor);
        mat.opacity = baseOpacity;
        mat.roughness = state.material_visual?.roughness ?? 0.7;
        mat.metalness = state.material_visual?.metalness ?? 0.1;
      }
    });
  }, [simData, activeComponentStates, selectedCompId, explodeFactor, viewMode3D, impactedOnly]);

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
      title: `${newCompId}: Hypothetical ${newFaultType.replace(/_/g, ' ')}`,
      description:
        newFaultType === 'material_downgrade'
          ? `Hypothetical sandbox material substitution to ${newProposedMaterial}.`
          : `Hypothetical sandbox ${newFaultType.replace(/_/g, ' ')} on ${newCompId}.`,
      proposed_material: newFaultType === 'material_downgrade' ? newProposedMaterial : undefined,
      rework_exposure_usd: newFaultType === 'material_downgrade' ? 3200 : 1850,
      carbon_delta_kg: newFaultType === 'material_downgrade' ? -120 : 95,
      resolved: false,
    };
    const updated = [...simData.faults, newFault];
    setInjectorOpen(false);
    setActiveStage(newFaultStage);
    await runSimulation(preset, updated, false);
    toast.success(`Added hypothetical scenario condition on ${newCompId}`);
  };

  const handoverBadgeClass =
    currentStageSnapshot?.handover_status === 'READY'
      ? 'bg-emerald-500/20 border-emerald-400/50 text-emerald-300'
      : currentStageSnapshot?.handover_status === 'BLOCKED'
      ? 'bg-rose-500/20 border-rose-400/50 text-rose-300'
      : currentStageSnapshot?.handover_status === 'CONDITIONAL'
      ? 'bg-amber-500/20 border-amber-400/50 text-amber-300'
      : 'bg-blue-500/20 border-blue-400/50 text-blue-300';

  return (
    <div className="flex-1 flex flex-col h-full bg-transparent overflow-hidden font-sans select-none">
      {/* Top Sandbox Toolbar */}
      <div className="h-14 liquid-glass border-b border-white/[0.12] px-4 flex items-center justify-between gap-2 z-10 shrink-0 font-mono text-xs overflow-x-auto no-scrollbar">
        <div className="flex items-center space-x-2.5 shrink-0">
          <div className="flex items-center space-x-1.5 px-2.5 py-1.5 rounded-lg bg-blue-500/15 border border-blue-400/40 text-blue-200 font-semibold whitespace-nowrap">
            <FlaskConical className="w-3.5 h-3.5 text-blue-300" />
            <span>Sandbox</span>
          </div>

          <select
            value={preset}
            onChange={(e) => {
              setSelectedCompId(null);
              setPreset(e.target.value as 'commercial_3storey' | 'duplex_ifc' | 'active_run');
            }}
            className="glass-input rounded-lg px-2.5 py-1.5 text-xs text-slate-200 cursor-pointer"
          >
            <option value="commercial_3storey">Sample: 3-Storey Frame</option>
            <option value="duplex_ifc">Benchmark: Duplex IFC</option>
            <option value="active_run">Active Project Run</option>
          </select>

          {/* View Mode Switcher: Cutaway | Exploded | Plan | Table */}
          <div className="glass-segmented flex items-center space-x-0.5 p-0.5">
            {[
              { id: 'cutaway' as const, label: 'Cutaway', icon: <Eye className="w-3 h-3" /> },
              { id: 'exploded' as const, label: 'Exploded', icon: <Layers className="w-3 h-3" /> },
              { id: 'plan' as const, label: 'Plan', icon: <Compass className="w-3 h-3" /> },
              { id: 'table' as const, label: 'Table', icon: <Table2 className="w-3 h-3" /> },
            ].map((v) => (
              <button
                key={v.id}
                onClick={() => setViewMode3D(v.id)}
                className={`px-2 py-1 rounded text-[11px] flex items-center space-x-1 cursor-pointer ${
                  viewMode3D === v.id
                    ? 'bg-blue-500/25 text-blue-200 font-semibold border border-blue-500/45'
                    : 'text-slate-400 hover:text-white'
                }`}
              >
                {v.icon}
                <span>{v.label}</span>
              </button>
            ))}
          </div>

          {/* Timeline Mode Switcher */}
          <div className="glass-segmented flex items-center space-x-0.5 p-0.5">
            <button
              onClick={() => setTimelineMode('stages')}
              className={`px-2 py-1 rounded text-[11px] cursor-pointer ${
                timelineMode === 'stages' ? 'bg-blue-500/25 text-blue-200 font-semibold' : 'text-slate-400 hover:text-white'
              }`}
            >
              Delivery (1–5)
            </button>
            <button
              onClick={() => setTimelineMode('years')}
              className={`px-2 py-1 rounded text-[11px] cursor-pointer ${
                timelineMode === 'years' ? 'bg-blue-500/25 text-blue-200 font-semibold' : 'text-slate-400 hover:text-white'
              }`}
            >
              0–10 Yr Horizon
            </button>
          </div>
        </div>

        <div className="flex items-center space-x-2 shrink-0">
          <button
            onClick={() => setImpactedOnly(!impactedOnly)}
            className={`glass-btn px-2.5 py-1.5 rounded-lg text-[11px] cursor-pointer ${
              impactedOnly ? 'border-purple-400/60 text-purple-200 bg-purple-500/15' : 'text-slate-300'
            }`}
          >
            {impactedOnly ? 'Impacted Only' : 'All Members'}
          </button>

          <button
            onClick={() => setInjectorOpen(!injectorOpen)}
            className="glass-btn px-2.5 py-1.5 rounded-lg text-[11px] font-semibold text-amber-300 border-amber-400/40 flex items-center space-x-1 cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>Create Scenario</span>
          </button>

          <button
            onClick={() => void runSimulation(preset, simData?.faults, true)}
            className="glass-btn px-2.5 py-1.5 rounded-lg text-[11px] font-semibold text-emerald-300 border-emerald-500/40 flex items-center space-x-1 cursor-pointer"
          >
            <CheckCircle2 className="w-3.5 h-3.5" />
            <span>Model Mitigated</span>
          </button>

          <button
            onClick={handleResetCamera}
            className="glass-btn px-2 py-1.5 rounded-lg text-[11px] text-slate-300 flex items-center space-x-1 cursor-pointer"
            title="Reset 3D Camera"
          >
            <Box className="w-3.5 h-3.5" />
          </button>

          <button
            onClick={() => {
              setActiveStage(1);
              setActiveYear(0);
              setIsPlaying(false);
              void runSimulation(preset, undefined, false);
            }}
            className="glass-btn px-2.5 py-1.5 rounded-lg text-[11px] text-slate-300 flex items-center space-x-1 cursor-pointer"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            <span>Reset</span>
          </button>
        </div>
      </div>

      {/* Inline Scenario Creator Bar */}
      {injectorOpen && simData && (
        <div className="liquid-glass-elevated border-b border-amber-500/30 px-4 py-2.5 flex flex-wrap items-center gap-3 text-xs font-mono z-10">
          <span className="text-amber-300 font-bold">Hypothetical Condition:</span>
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
            <option value={2}>Stage 2 (Audit)</option>
            <option value={3}>Stage 3 (Rev B)</option>
            <option value={4}>Stage 4 (Site)</option>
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
          <button onClick={() => void handleInjectFault()} className="glass-btn-primary px-3 py-1 rounded-lg font-bold cursor-pointer">
            Apply Hypothesis
          </button>
        </div>
      )}

      {/* Main Viewport + Right Telemetry Panel */}
      <div className="flex-1 min-h-0 grid grid-cols-1 lg:grid-cols-4 overflow-hidden relative">
        <div className="lg:col-span-3 relative h-full w-full overflow-hidden">
          {loading && (
            <div className="absolute inset-0 z-20 flex items-center justify-center liquid-glass-elevated text-blue-300 font-mono text-xs">
              Simulating Coordination Scenario...
            </div>
          )}

          {/* Top Floating HUD: Coverage & Mode */}
          <div className="absolute top-3 left-3 z-20 flex flex-wrap items-center gap-2">
            {timelineMode === 'stages' && currentStageSnapshot && (
              <>
                <div className="liquid-glass-elevated border border-white/[0.15] rounded-lg px-3 py-1 font-mono text-xs font-semibold text-white">
                  {currentStageSnapshot.label} · {currentStageSnapshot.subtitle}
                </div>
                <div className={`border rounded-lg px-2.5 py-1 font-mono text-[11px] font-semibold ${handoverBadgeClass}`}>
                  GATE: {currentStageSnapshot.handover_status}
                </div>
              </>
            )}
            {timelineMode === 'years' && currentYearCheckpoint && (
              <div className="liquid-glass-elevated border border-white/[0.15] rounded-lg px-3 py-1 font-mono text-xs font-semibold text-white">
                {currentYearCheckpoint.milestone_label} ({yearPath === 'unresolved' ? 'Current Unresolved Path' : 'Mitigated Path'})
              </div>
            )}
            {yearData && (
              <div className="liquid-glass-subtle border border-white/[0.12] rounded-lg px-2.5 py-1 font-mono text-[10px] text-slate-300">
                Geometry: {yearData.geometry_coverage === 'source_backed' ? 'Source-Backed (IFC)' : 'Approximate from 2D'}
              </div>
            )}
          </div>

          {viewMode3D === 'table' ? (
            <div className="h-full overflow-y-auto p-14 pt-14">
              <div className="liquid-glass rounded-xl overflow-hidden border border-white/[0.1]">
                <table className="w-full text-left text-xs font-mono">
                  <thead className="bg-black/50 border-b border-white/[0.1] text-slate-400 text-[10px] uppercase">
                    <tr>
                      <th className="p-3">Component</th>
                      <th className="p-3">Type</th>
                      <th className="p-3">Floor</th>
                      <th className="p-3">Material</th>
                      <th className="p-3">Status</th>
                      <th className="p-3">Note</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/[0.06]">
                    {(simData?.base_model.components || []).map((c) => {
                      const st = activeComponentStates[c.id];
                      if (impactedOnly && !st?.has_defect && !st?.is_impacted) return null;
                      return (
                        <tr
                          key={c.id}
                          onClick={() => setSelectedCompId(c.id)}
                          className={`cursor-pointer hover:bg-white/[0.05] ${selectedCompId === c.id ? 'bg-blue-500/15' : ''}`}
                        >
                          <td className="p-3 font-bold text-white">{c.id}</td>
                          <td className="p-3 text-slate-300">{c.type}</td>
                          <td className="p-3 text-slate-400">{c.floor_name}</td>
                          <td className="p-3 text-blue-300">{st?.active_material || c.specified_material}</td>
                          <td className="p-3 uppercase text-[10px] font-bold">
                            <span className={
                              st?.visual_state === 'defect' ? 'text-rose-400' :
                              st?.visual_state === 'impacted' ? 'text-purple-400' :
                              st?.visual_state === 'resolved' ? 'text-emerald-400' : 'text-slate-400'
                            }>
                              {st?.visual_state || 'normal'}
                            </span>
                          </td>
                          <td className="p-3 text-slate-400 truncate max-w-xs">{st?.stage_note}</td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </div>
          ) : (
            <div ref={mountRef} className="w-full h-full cursor-grab active:cursor-grabbing" />
          )}

          {/* Bottom-Left Compact Legend */}
          {viewMode3D !== 'table' && (
            <div className="absolute bottom-3 left-3 liquid-glass-elevated rounded-lg p-3 text-[11px] font-mono pointer-events-none shadow-xl">
              <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-slate-300">
                <span className="flex items-center space-x-1.5">
                  <span className="w-2.5 h-2.5 rounded-sm bg-rose-500 inline-block" />
                  <span>Active Issue</span>
                </span>
                <span className="flex items-center space-x-1.5">
                  <span className="w-2.5 h-2.5 rounded-sm bg-purple-500 inline-block" />
                  <span>Impacted Member</span>
                </span>
                <span className="flex items-center space-x-1.5">
                  <span className="w-2.5 h-2.5 rounded-sm bg-emerald-500 inline-block" />
                  <span>Added / Mitigated</span>
                </span>
                <span className="flex items-center space-x-1.5">
                  <span className="w-2.5 h-2.5 rounded-sm bg-blue-500 inline-block" />
                  <span>Selected</span>
                </span>
              </div>
            </div>
          )}
        </div>

        {/* Right Scrollable Sandbox Panel */}
        <div className="liquid-glass border-l border-white/[0.08] p-4 pb-20 h-full min-h-0 max-h-full overflow-y-auto overscroll-contain space-y-4 select-text">
          {timelineMode === 'years' && currentYearCheckpoint ? (
            <>
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="glass-badge bg-blue-500/20 border-blue-400/40 text-blue-300 font-mono">
                    YEAR {currentYearCheckpoint.year} CHECKPOINT
                  </span>
                  <div className="glass-segmented flex p-0.5 text-[10px] font-mono">
                    <button
                      onClick={() => setYearPath('unresolved')}
                      className={`px-2 py-0.5 rounded cursor-pointer ${yearPath === 'unresolved' ? 'bg-rose-500/25 text-rose-200 font-bold' : 'text-slate-400'}`}
                    >
                      Unresolved
                    </button>
                    <button
                      onClick={() => setYearPath('mitigated')}
                      className={`px-2 py-0.5 rounded cursor-pointer ${yearPath === 'mitigated' ? 'bg-emerald-500/25 text-emerald-200 font-bold' : 'text-slate-400'}`}
                    >
                      Mitigated
                    </button>
                  </div>
                </div>
                <h2 className="text-sm font-bold text-white font-mono">{currentYearCheckpoint.milestone_label}</h2>
                <p className="text-xs text-slate-300 leading-relaxed">{currentYearCheckpoint.coordination_summary}</p>
              </div>

              {/* Uncertainty Ranges */}
              <div className="space-y-2 font-mono tabular-nums">
                <div className="liquid-glass-subtle p-3 rounded-lg border border-amber-500/30 space-y-1">
                  <div className="flex justify-between text-[10px] text-amber-300 uppercase font-bold">
                    <span>Modeled Cost Exposure</span>
                    <span>{currentYearCheckpoint.cost_exposure_usd.basis.replace('_', ' ')}</span>
                  </div>
                  <div className="text-base font-bold text-white">
                    ${currentYearCheckpoint.cost_exposure_usd.base.toLocaleString()}
                  </div>
                  <div className="text-[10px] text-slate-400">
                    Range: ${currentYearCheckpoint.cost_exposure_usd.low.toLocaleString()} – ${currentYearCheckpoint.cost_exposure_usd.high.toLocaleString()}
                  </div>
                  <div className="text-[10px] text-slate-500">{currentYearCheckpoint.cost_exposure_usd.note}</div>
                </div>

                <div className="liquid-glass-subtle p-3 rounded-lg border border-emerald-500/30 space-y-1">
                  <div className="flex justify-between text-[10px] text-emerald-300 uppercase font-bold">
                    <span>Carbon Delta (A1–A3)</span>
                    <span>{currentYearCheckpoint.carbon_delta_kg.basis.replace('_', ' ')}</span>
                  </div>
                  <div className="text-base font-bold text-white">
                    {currentYearCheckpoint.carbon_delta_kg.base > 0 ? '+' : ''}
                    {currentYearCheckpoint.carbon_delta_kg.base} kg CO2e
                  </div>
                  <div className="text-[10px] text-slate-400">
                    Range: {currentYearCheckpoint.carbon_delta_kg.low} to {currentYearCheckpoint.carbon_delta_kg.high} kg
                  </div>
                </div>
              </div>
            </>
          ) : currentStageSnapshot && (
            <>
              <div>
                <span className="glass-badge bg-blue-500/20 border-blue-400/40 text-blue-300 font-mono">
                  DELIVERY STAGE {currentStageSnapshot.stage} OF 5
                </span>
                <h2 className="text-sm font-bold text-white mt-2 font-mono">{currentStageSnapshot.subtitle}</h2>
                <p className="text-xs text-slate-300 mt-1 leading-relaxed">{currentStageSnapshot.narrative}</p>
              </div>

              <div className="grid grid-cols-2 gap-2 font-mono tabular-nums">
                <div className="liquid-glass-subtle p-2.5 rounded-lg border border-rose-500/30">
                  <div className="text-[10px] text-rose-400 uppercase font-bold">Active Issues</div>
                  <div className="text-lg font-bold text-white">{currentStageSnapshot.active_inconsistencies_count}</div>
                </div>
                <div className="liquid-glass-subtle p-2.5 rounded-lg border border-purple-500/30">
                  <div className="text-[10px] text-purple-400 uppercase font-bold">Impacted</div>
                  <div className="text-lg font-bold text-white">{currentStageSnapshot.impacted_components_count}</div>
                </div>
                <div className="liquid-glass-subtle p-2.5 rounded-lg border border-amber-500/30">
                  <div className="text-[10px] text-amber-400 uppercase font-bold">Est. Rework</div>
                  <div className="text-sm font-bold text-rose-300">
                    ${currentStageSnapshot.cumulative_rework_exposure_usd.toLocaleString()}
                  </div>
                </div>
                <div className="liquid-glass-subtle p-2.5 rounded-lg border border-emerald-500/30">
                  <div className="text-[10px] text-emerald-400 uppercase font-bold">CO2e Delta</div>
                  <div className="text-sm font-bold text-white">
                    {currentStageSnapshot.cumulative_carbon_delta_kg > 0 ? '+' : ''}
                    {currentStageSnapshot.cumulative_carbon_delta_kg} kg
                  </div>
                </div>
              </div>
            </>
          )}

          {/* Events / Inconsistencies List */}
          <div className="space-y-2">
            <div className="text-[10px] font-mono uppercase text-slate-400 font-bold flex items-center space-x-1.5">
              <ShieldAlert className="w-3.5 h-3.5 text-rose-400" />
              <span>Scenario Events ({activeEvents.length})</span>
            </div>
            {activeEvents.length === 0 ? (
              <div className="liquid-glass-subtle p-3 rounded-lg text-xs text-emerald-300 font-mono flex items-center space-x-2">
                <Sparkles className="w-4 h-4" />
                <span>Zero inconsistencies at this baseline.</span>
              </div>
            ) : (
              activeEvents.map((ev) => (
                <div
                  key={ev.event_id}
                  onClick={() => setSelectedCompId(ev.component_id)}
                  className={`p-3 rounded-lg border text-xs font-mono cursor-pointer transition-colors space-y-1.5 ${
                    ev.resolved
                      ? 'bg-emerald-500/10 border-emerald-500/30'
                      : selectedCompId === ev.component_id
                      ? 'bg-rose-500/15 border-rose-400/60'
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
                    {timelineMode === 'stages' && (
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
                        <span>{ev.resolved ? 'Mitigated' : 'Mitigate'}</span>
                      </button>
                    )}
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

          {selectedComp && (
            <div className="liquid-glass-elevated p-3 rounded-lg text-xs font-mono space-y-1 border border-blue-500/30">
              <div className="text-[10px] text-blue-400 font-bold uppercase">
                Selected Member: {selectedComp.id}
              </div>
              <div className="text-slate-200">{selectedComp.label}</div>
              <div className="text-[11px] text-slate-400">
                State: {activeComponentStates[selectedComp.id]?.stage_note}
              </div>
            </div>
          )}

          <div className="text-[10px] text-slate-500 font-mono leading-relaxed pt-2 border-t border-white/[0.06]">
            {timelineMode === 'years' ? yearData?.disclaimer : simData?.disclaimer}
          </div>
        </div>
      </div>

      {/* Bottom Interactive Timeline Scrubber */}
      <div className="h-16 liquid-glass border-t border-white/[0.12] px-4 flex items-center space-x-4 z-20 shrink-0 font-mono">
        <button
          onClick={() => {
            if (timelineMode === 'stages' && activeStage >= 5 && !isPlaying) setActiveStage(1);
            if (timelineMode === 'years' && activeYear >= 10 && !isPlaying) setActiveYear(0);
            setIsPlaying(!isPlaying);
          }}
          className="glass-btn-primary px-4 py-2 rounded-lg text-xs font-bold flex items-center space-x-2 cursor-pointer shrink-0"
        >
          {isPlaying ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5 fill-current" />}
          <span>{isPlaying ? 'Pause' : timelineMode === 'years' ? 'Play 0–10 Yr' : 'Play Stages'}</span>
        </button>

        {timelineMode === 'stages' ? (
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
                  className={`px-3 py-1.5 rounded-lg border text-left transition-colors cursor-pointer flex items-center justify-between ${
                    isActive
                      ? 'bg-blue-500/25 border-blue-400/70 text-white'
                      : st.stage < activeStage
                      ? 'bg-white/[0.05] border-white/[0.12] text-slate-200'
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
        ) : (
          <div className="flex-1 grid grid-cols-5 gap-2">
            {((yearPath === 'unresolved' ? yearData?.unresolved_path : yearData?.mitigated_path) || []).map((cp) => {
              const isActive = cp.year === activeYear;
              return (
                <button
                  key={cp.year}
                  onClick={() => {
                    setIsPlaying(false);
                    setActiveYear(cp.year);
                  }}
                  className={`px-3 py-1.5 rounded-lg border text-left transition-colors cursor-pointer flex items-center justify-between ${
                    isActive
                      ? 'bg-blue-500/25 border-blue-400/70 text-white'
                      : 'bg-transparent border-white/[0.08] text-slate-300 hover:bg-white/[0.04]'
                  }`}
                >
                  <span className="text-[11px] font-bold truncate">Year {cp.year}</span>
                  <span className="text-[10px] text-slate-400">${Math.round(cp.cost_exposure_usd.base).toLocaleString()}</span>
                </button>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
};
