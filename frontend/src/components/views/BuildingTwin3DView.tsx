import React, { useEffect, useRef, useState } from 'react';
import * as THREE from 'three';
import {
  Box,
  Layers,
  RotateCcw,
  AlertTriangle,
  CheckCircle2,
  Sliders,
  FileSpreadsheet,
  FileWarning,
  Eye,
  Info,
  GitCompare,
  TrendingDown,
  DollarSign,
  Maximize2,
  Compass,
  ArrowRight,
  ShieldAlert,
  Hammer,
  Plus,
  Minus,
  Grid3X3,
  Focus,
  Camera,
} from 'lucide-react';
import { toast } from 'sonner';
import { projectApi } from '../../services/projectApi';
import {
  BuildingComponent3D,
  BuildingModel3D,
  RevisionIntelligenceDiff,
  SubstitutionEvaluation,
  WhatIfSimulationResult,
} from '../../types/project';

interface BuildingTwin3DViewProps {
  projectId: string | null;
  runId: string | null;
  onOpenFindings?: () => void;
}

type MainTwinMode = 'twin' | 'revisions' | 'whatif';

export const BuildingTwin3DView: React.FC<BuildingTwin3DViewProps> = ({
  projectId,
  runId,
  onOpenFindings,
}) => {
  const mountRef = useRef<HTMLDivElement>(null);
  const [model, setModel] = useState<BuildingModel3D | null>(null);
  const [loading, setLoading] = useState(false);
  const [selectedComp, setSelectedComp] = useState<BuildingComponent3D | null>(null);

  // Active View Modes: Twin, Revision Intelligence, What-If Simulator
  const [mainMode, setMainMode] = useState<MainTwinMode>('twin');

  // Multi-Floor & Exploded Axonometric View
  const [selectedFloor, setSelectedFloor] = useState<number | 'all'>('all');
  const [explodeFactor, setExplodeFactor] = useState<number>(0.0); // 0.0 to 1.0

  // What-If Simulator State
  const [whatIfAction, setWhatIfAction] = useState<'modify_dimensions' | 'substitute_material' | 'remove_component'>('modify_dimensions');
  const [proposedMaterial, setProposedMaterial] = useState<string>('M20');
  const [proposedDepthMm, setProposedDepthMm] = useState<number>(400);
  const [whatIfResult, setWhatIfResult] = useState<WhatIfSimulationResult | null>(null);
  const [simulating, setSimulating] = useState(false);

  // Revision Intelligence State
  const [revisionDiff, setRevisionDiff] = useState<RevisionIntelligenceDiff | null>(null);
  const [loadingDiff, setLoadingDiff] = useState(false);
  const [selectedDiffFilter, setSelectedDiffFilter] = useState<'all' | 'added' | 'removed' | 'modified' | 'impacts'>('all');

  // Legacy scenario comparison
  const [activeScenario, setActiveScenario] = useState<'original' | 'substituted' | 'impact'>('original');

  // Material Isolation & Filter State
  const [selectedMaterialFilter, setSelectedMaterialFilter] = useState<string>('all');
  const [isolateMaterial, setIsolateMaterial] = useState<boolean>(false);

  const sceneRef = useRef<THREE.Scene | null>(null);
  const meshMapRef = useRef<Map<string, THREE.Mesh>>(new Map());
  const cameraRef = useRef<THREE.PerspectiveCamera | null>(null);
  const sphericalRef = useRef<THREE.Spherical | null>(null);
  const rendererRef = useRef<THREE.WebGLRenderer | null>(null);
  const [wireframeVisible, setWireframeVisible] = useState(true);

  const handleZoom = (delta: number) => {
    if (!cameraRef.current || !sphericalRef.current) return;
    sphericalRef.current.radius = Math.max(8, Math.min(80, sphericalRef.current.radius + delta));
    cameraRef.current.position.setFromSpherical(sphericalRef.current);
    cameraRef.current.lookAt(0, 3.5, 0);
  };

  const handleResetCamera = () => {
    if (!cameraRef.current || !sphericalRef.current) return;
    sphericalRef.current.set(38, Math.PI / 3.2, Math.PI / 4.2);
    cameraRef.current.position.setFromSpherical(sphericalRef.current);
    cameraRef.current.lookAt(0, 3.5, 0);
  };

  const handleToggleWireframe = () => {
    setWireframeVisible((prev) => {
      const next = !prev;
      meshMapRef.current.forEach((mesh) => {
        mesh.children.forEach((child) => {
          if (child instanceof THREE.LineSegments) {
            child.visible = next;
          }
        });
      });
      return next;
    });
  };

  const handleFocusSelected = () => {
    if (!selectedComp || !cameraRef.current || !sphericalRef.current) return;
    sphericalRef.current.radius = 16;
    cameraRef.current.position.set(selectedComp.x + 10, selectedComp.y + 8, selectedComp.z + 10);
    cameraRef.current.lookAt(selectedComp.x, selectedComp.y, selectedComp.z);
  };

  const handleCaptureSnapshot = () => {
    if (!rendererRef.current || !sceneRef.current || !cameraRef.current) return;
    rendererRef.current.render(sceneRef.current, cameraRef.current);
    const dataUrl = rendererRef.current.domElement.toDataURL('image/png');
    const a = document.createElement('a');
    a.href = dataUrl;
    a.download = `specmismatch-twin-${Date.now()}.png`;
    a.click();
    toast.success('3D digital twin viewport snapshot downloaded');
  };

  // 1. Fetch 3D Multi-Floor Building Model
  useEffect(() => {
    if (!projectId || !runId) {
      setModel(null);
      return;
    }
    setLoading(true);
    projectApi
      .getBuilding3DModel(projectId, runId)
      .then((data: BuildingModel3D) => {
        setModel(data);
        if (data.components.length > 0) {
          const defective = data.components.find((c) => c.has_defect) || data.components[0];
          setSelectedComp(defective);
          if (defective.height) setProposedDepthMm(Math.round(defective.height * 1000));
        }
      })
      .catch((err) => {
        toast.error(err instanceof Error ? err.message : 'Failed to load 3D building twin');
      })
      .finally(() => setLoading(false));
  }, [projectId, runId]);

  // 2. Fetch Revision Intelligence when switching to 'revisions' mode
  useEffect(() => {
    if (mainMode !== 'revisions' || !projectId || !runId) return;
    if (revisionDiff) return; // already loaded
    setLoadingDiff(true);
    projectApi
      .getRevisionIntelligence(projectId, runId)
      .then((diff) => {
        setRevisionDiff(diff);
      })
      .catch((err) => {
        toast.error('Failed to load Revision Intelligence diff');
      })
      .finally(() => setLoadingDiff(false));
  }, [mainMode, projectId, runId, revisionDiff]);

  // Sync selected component depth when selection changes
  useEffect(() => {
    if (selectedComp) {
      setProposedDepthMm(Math.round(selectedComp.height * 1000));
      setWhatIfResult(null);
    }
  }, [selectedComp]);

  // 3. Three.js Scene Setup & WebGL Rendering
  useEffect(() => {
    if (!mountRef.current || !model) return;

    const width = mountRef.current.clientWidth;
    const height = mountRef.current.clientHeight;

    const scene = new THREE.Scene();
    scene.background = null; // Transparent: allows designer studio background to shine through
    sceneRef.current = scene;

    // Grid Floor
    const grid = new THREE.GridHelper(32, 32, 0x0284c7, 0x1e293b);
    grid.position.y = -0.15;
    if (grid.material instanceof THREE.Material) {
      grid.material.opacity = 0.35;
      grid.material.transparent = true;
    }
    scene.add(grid);

    // Dynamic Architectural Lighting
    const ambientLight = new THREE.AmbientLight(0xffffff, 0.75);
    scene.add(ambientLight);

    const dirLight = new THREE.DirectionalLight(0x38bdf8, 1.3);
    dirLight.position.set(12, 22, 16);
    scene.add(dirLight);

    const backLight = new THREE.DirectionalLight(0x818cf8, 0.6);
    backLight.position.set(-12, 12, -16);
    scene.add(backLight);

    // Camera
    const camera = new THREE.PerspectiveCamera(45, width / height, 0.1, 1000);
    camera.position.set(18, 16, 24);
    camera.lookAt(0, 3.5, 0);
    cameraRef.current = camera;

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, preserveDrawingBuffer: true });
    renderer.setSize(width, height);
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    mountRef.current.innerHTML = '';
    mountRef.current.appendChild(renderer.domElement);
    rendererRef.current = renderer;

    // Build Meshes
    meshMapRef.current.clear();

    model.components.forEach((c) => {
      const geo = new THREE.BoxGeometry(c.width, c.height, c.depth);

      // Material-aware physical rendering
      let color = c.material_visual?.color ?? 0x94a3b8;
      let opacity = c.material_visual?.opacity ?? 0.85;
      let roughness = c.material_visual?.roughness ?? 0.70;
      let metalness = c.material_visual?.metalness ?? 0.10;
      let transparent = true;

      // If component does not have an explicit material_visual, fallback to structural type baseline
      if (!c.material_visual) {
        if (c.type === 'column') {
          color = 0x0284c7;
        } else if (c.type === 'beam') {
          color = 0x0ea5e9;
        } else if (c.type === 'slab') {
          color = 0x334155;
          opacity = 0.55;
        } else if (c.type === 'wall') {
          color = 0x475569;
          opacity = 0.75;
        }
      }

      // Material Filter / Isolation Mode
      const matCat = c.material_category || 'concrete';
      const isFilteredOut = selectedMaterialFilter !== 'all' && matCat !== selectedMaterialFilter;
      if (isFilteredOut) {
        if (isolateMaterial) {
          opacity = 0.05;
          color = 0x1e293b;
        } else {
          opacity = 0.20;
        }
      }

      if (c.has_defect) {
        color = 0xef4444; // Defect Red
        opacity = 0.95;
      }

      const mat = new THREE.MeshStandardMaterial({
        color,
        transparent,
        opacity,
        roughness,
        metalness,
      });

      const mesh = new THREE.Mesh(geo, mat);
      mesh.position.set(c.x, c.y, c.z);
      if (c.rotation_y) mesh.rotation.y = c.rotation_y;

      // Add component edge wireframes
      const edges = new THREE.EdgesGeometry(geo);
      const lineMat = new THREE.LineBasicMaterial({
        color: c.has_defect ? 0xfca5a5 : 0x38bdf8,
        linewidth: 1,
      });
      const wireframe = new THREE.LineSegments(edges, lineMat);
      mesh.add(wireframe);

      mesh.userData = { componentId: c.id, base_y: c.y, floor_level: c.floor_level };
      scene.add(mesh);
      meshMapRef.current.set(c.id, mesh);
    });

    // Orbit Drag Interaction
    let isDragging = false;
    let prevMouse = { x: 0, y: 0 };
    let spherical = new THREE.Spherical(38, Math.PI / 3.2, Math.PI / 4.2);
    sphericalRef.current = spherical;

    const onMouseDown = (e: MouseEvent) => {
      isDragging = true;
      prevMouse = { x: e.clientX, y: e.clientY };
    };

    const onMouseMove = (e: MouseEvent) => {
      if (!isDragging) return;
      const deltaX = e.clientX - prevMouse.x;
      const deltaY = e.clientY - prevMouse.y;
      prevMouse = { x: e.clientX, y: e.clientY };

      spherical.theta -= deltaX * 0.008;
      spherical.phi = Math.max(0.1, Math.min(Math.PI / 2 - 0.05, spherical.phi - deltaY * 0.008));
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

    // Raycast on Click to Select Component
    const raycaster = new THREE.Raycaster();
    const mouse = new THREE.Vector2();

    const onClick = (e: MouseEvent) => {
      if (!mountRef.current) return;
      const rect = mountRef.current.getBoundingClientRect();
      mouse.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      mouse.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;

      raycaster.setFromCamera(mouse, camera);
      const meshes = Array.from(meshMapRef.current.values()).filter((m) => m.visible);
      const intersects = raycaster.intersectObjects(meshes, false);

      if (intersects.length > 0) {
        const hitId = intersects[0].object.userData.componentId;
        const target = model.components.find((c) => c.id === hitId);
        if (target) {
          setSelectedComp(target);
        }
      }
    };

    const dom = renderer.domElement;
    dom.addEventListener('mousedown', onMouseDown);
    window.addEventListener('mousemove', onMouseMove);
    window.addEventListener('mouseup', onMouseUp);
    dom.addEventListener('wheel', onWheel);
    dom.addEventListener('click', onClick);

    let animId: number;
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
  }, [model]);

  // 4. Update Exploded View & Floor Isolation
  useEffect(() => {
    if (!model) return;
    meshMapRef.current.forEach((mesh, id) => {
      const comp = model.components.find((c) => c.id === id);
      if (!comp) return;

      // Vertical exploded offset: lift upper floors smoothly
      const liftOffset = comp.floor_level * explodeFactor * 4.8;
      mesh.position.y = comp.y + liftOffset;

      // Floor isolation visibility
      if (selectedFloor === 'all') {
        mesh.visible = true;
      } else {
        mesh.visible = comp.floor_level === selectedFloor;
      }
    });
  }, [model, explodeFactor, selectedFloor]);

  // 5. Dynamic Highlighting Based on Active Mode
  useEffect(() => {
    if (!model) return;

    meshMapRef.current.forEach((mesh, id) => {
      const comp = model.components.find((c) => c.id === id);
      if (!comp) return;

      const mat = mesh.material as THREE.MeshStandardMaterial;
      const isSelected = selectedComp?.id === id;

      if (mainMode === 'twin') {
        // Standard Digital Twin View: Material-aware rendering
        const matCat = comp.material_category || 'concrete';
        const isFilteredOut = selectedMaterialFilter !== 'all' && matCat !== selectedMaterialFilter;

        if (isSelected) {
          mat.color.setHex(0x38bdf8); // Bright Cyan
          mat.opacity = 1.0;
        } else if (comp.has_defect) {
          mat.color.setHex(0xef4444); // Red Defect
          mat.opacity = 0.95;
        } else if (isFilteredOut) {
          if (isolateMaterial) {
            mat.opacity = 0.05;
            mat.color.setHex(0x1e293b);
          } else {
            mat.opacity = 0.20;
            mat.color.setHex(comp.material_visual?.color ?? 0x94a3b8);
          }
        } else {
          // True Material Color & PBR Properties
          const baseColor = comp.material_visual?.color ?? (
            comp.type === 'column' ? 0x0284c7 :
            comp.type === 'beam' ? 0x0ea5e9 :
            comp.type === 'slab' ? 0x334155 : 0x475569
          );
          const baseOpacity = comp.material_visual?.opacity ?? (
            comp.type === 'slab' ? 0.55 : 0.85
          );
          mat.color.setHex(baseColor);
          mat.opacity = baseOpacity;
          mat.roughness = comp.material_visual?.roughness ?? 0.70;
          mat.metalness = comp.material_visual?.metalness ?? 0.10;
        }
      } else if (mainMode === 'revisions') {
        // Revision Intelligence Differential
        const isModified = comp.id === 'B107' || comp.id === 'COL-102';
        const isAdded = comp.id === 'WALL-W-L1';
        const isImpacted = comp.id === 'SLAB-L1' || comp.id === 'COL-106';

        if (isSelected) {
          mat.color.setHex(0x38bdf8);
          mat.opacity = 1.0;
        } else if (isAdded) {
          mat.color.setHex(0x10b981); // Green Added
          mat.opacity = 0.95;
        } else if (isModified) {
          mat.color.setHex(0xf59e0b); // Amber Modified
          mat.opacity = 1.0;
        } else if (isImpacted) {
          mat.color.setHex(0xa855f7); // Purple Impacted Downstream
          mat.opacity = 0.85;
        } else {
          mat.color.setHex(0x1e293b);
          mat.opacity = 0.25; // Dim unchanged members
        }
      } else if (mainMode === 'whatif') {
        // What-If Scenario Simulator
        const isTarget = isSelected;
        const isAffected = whatIfResult?.affected_components.includes(id);

        if (isTarget) {
          mat.color.setHex(0xf59e0b); // Amber Scenario Target
          mat.opacity = 1.0;
        } else if (isAffected) {
          mat.color.setHex(0xa855f7); // Purple Affected
          mat.opacity = 0.9;
        } else {
          mat.color.setHex(0x1e293b);
          mat.opacity = 0.3;
        }
      }
    });
  }, [mainMode, selectedComp, whatIfResult, model, selectedMaterialFilter, isolateMaterial]);

  // 6. Execute What-If Scenario Simulation
  const handleRunWhatIfSimulation = async () => {
    if (!projectId || !runId || !selectedComp) return;
    setSimulating(true);
    try {
      const res = await projectApi.simulateWhatIfScenario(projectId, runId, {
        component_id: selectedComp.id,
        action: whatIfAction,
        proposed_material: whatIfAction === 'substitute_material' ? proposedMaterial : undefined,
        proposed_depth_mm: whatIfAction === 'modify_dimensions' ? proposedDepthMm : undefined,
      });
      setWhatIfResult(res);
      toast.success(`Simulated ${whatIfAction} on ${selectedComp.id}`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : 'What-if simulation failed');
    } finally {
      setSimulating(false);
    }
  };

  return (
    <div className="flex-1 flex flex-col h-full bg-transparent overflow-hidden font-sans select-none">
      {/* =========================================================================
          TOP BANNER: Mode Switcher, Floor Selector, Exploded Slider
          ========================================================================= */}
      <div className="h-14 liquid-glass border-b border-white/[0.12] px-4 flex items-center justify-between z-10 shrink-0 font-mono text-xs shadow-md">
        {/* Left: Product Mode Pill Switcher */}
        <div className="flex items-center space-x-3">
          <div className="glass-segmented flex items-center space-x-1 p-1">
            <button
              onClick={() => setMainMode('twin')}
              className={`flex items-center space-x-2 px-3.5 py-1.5 rounded-full text-xs font-bold transition-all duration-200 cursor-pointer ${
                mainMode === 'twin'
                  ? 'bg-gradient-to-r from-cyan-500/30 to-blue-500/30 border border-cyan-400/60 text-white shadow-[0_2px_12px_rgba(0,210,238,0.35),inset_0_1px_1px_rgba(255,255,255,0.4)]'
                  : 'text-slate-400 hover:text-white hover:bg-white/[0.06] border border-transparent'
              }`}
            >
              <Box className="w-3.5 h-3.5 text-cyan-400" />
              <span>3D Digital Twin</span>
            </button>

            <button
              onClick={() => setMainMode('revisions')}
              className={`flex items-center space-x-2 px-3.5 py-1.5 rounded-full text-xs font-bold transition-all duration-200 cursor-pointer ${
                mainMode === 'revisions'
                  ? 'bg-gradient-to-r from-amber-500/30 to-orange-500/30 border border-amber-400/60 text-white shadow-[0_2px_12px_rgba(245,158,11,0.35),inset_0_1px_1px_rgba(255,255,255,0.4)]'
                  : 'text-slate-400 hover:text-white hover:bg-white/[0.06] border border-transparent'
              }`}
            >
              <GitCompare className="w-3.5 h-3.5 text-amber-400" />
              <span>Revision Intelligence (Rev A ↔ Rev B)</span>
            </button>

            <button
              onClick={() => setMainMode('whatif')}
              className={`flex items-center space-x-2 px-3.5 py-1.5 rounded-full text-xs font-bold transition-all duration-200 cursor-pointer ${
                mainMode === 'whatif'
                  ? 'bg-gradient-to-r from-purple-500/30 to-fuchsia-500/30 border border-purple-400/60 text-white shadow-[0_2px_12px_rgba(168,85,247,0.35),inset_0_1px_1px_rgba(255,255,255,0.4)]'
                  : 'text-slate-400 hover:text-white hover:bg-white/[0.06] border border-transparent'
              }`}
            >
              <Sliders className="w-3.5 h-3.5 text-purple-400" />
              <span>What-If Simulator</span>
            </button>
          </div>
        </div>

        {/* Center: Floor Isolator */}
        <div className="flex items-center space-x-2">
          <span className="text-[10px] text-slate-400 uppercase font-bold tracking-wider">Storey:</span>
          <div className="flex items-center space-x-1 liquid-glass-subtle border border-white/[0.1] p-1 rounded-xl shadow-inner">
            {[
              { id: 'all' as const, label: 'All' },
              { id: 0 as const, label: 'L0 Ground' },
              { id: 1 as const, label: 'L1 Floor' },
              { id: 2 as const, label: 'L2 Upper' },
              { id: 3 as const, label: 'L3 Roof' },
            ].map((f) => (
              <button
                key={f.id}
                onClick={() => setSelectedFloor(f.id)}
                className={`px-2.5 py-1 rounded-lg text-[10px] font-mono font-bold transition-all cursor-pointer ${
                  selectedFloor === f.id
                    ? 'bg-cyan-500/25 text-cyan-200 border border-cyan-400/50 shadow-[0_0_8px_rgba(0,210,238,0.25)]'
                    : 'text-slate-400 hover:text-white hover:bg-white/[0.06] border border-transparent'
                }`}
              >
                {f.label}
              </button>
            ))}
          </div>
        </div>

        {/* Right: Exploded View Slider & Findings Link */}
        <div className="flex items-center space-x-3.5">
          <div className="flex items-center space-x-2.5 liquid-glass-subtle border border-white/[0.1] px-3.5 py-1.5 rounded-xl shadow-sm">
            <Layers className="w-3.5 h-3.5 text-cyan-400" />
            <span className="text-[10px] text-slate-300 font-bold whitespace-nowrap">Explode:</span>
            <input
              type="range"
              min="0"
              max="1"
              step="0.05"
              value={explodeFactor}
              onChange={(e) => setExplodeFactor(parseFloat(e.target.value))}
              className="w-24 accent-cyan-400 cursor-pointer"
              title="Drag to explode floors vertically"
            />
            <span className="text-[10px] text-cyan-300 font-bold font-mono w-8 text-right">
              {Math.round(explodeFactor * 100)}%
            </span>
          </div>

          {onOpenFindings && (
            <button
              onClick={onOpenFindings}
              className="glass-btn text-xs px-3.5 py-1.5 rounded-xl font-mono text-slate-200 hover:text-white flex items-center space-x-1.5 cursor-pointer shadow-sm"
            >
              <span>Findings Review</span>
              <ArrowRight className="w-3 h-3 text-cyan-400" />
            </button>
          )}
        </div>
      </div>

      {/* =========================================================================
          MAIN 3D VIEWPORT + CONTEXTUAL INTELLIGENCE SIDEBAR
          ========================================================================= */}
      <div className="flex-1 min-h-0 grid grid-cols-1 lg:grid-cols-4 overflow-hidden relative">
        {/* 3D WebGL Canvas */}
        <div className="lg:col-span-3 relative h-full w-full bg-transparent cursor-grab active:cursor-grabbing">
          {loading && (
            <div className="absolute inset-0 z-20 flex items-center justify-center liquid-glass-elevated text-cyan-300 font-mono text-xs space-x-2">
              <span className="w-2 h-2 rounded-full bg-cyan-400 animate-ping" />
              <span>Synthesizing Multi-Floor Digital Twin & Structural Graphs...</span>
            </div>
          )}

          {/* Top Floating HUD: Model Mode Badge & Material Explorer */}
          <div className="absolute top-4 left-4 z-20 flex flex-wrap items-center gap-2">
            {/* Model Mode Pill */}
            <div className="aurora-card border border-white/[0.12] rounded-xl px-3 py-1.5 flex items-center space-x-2 shadow-lg">
              <span className={`port-dot ${
                model?.model_mode === 'extracted'
                  ? 'port-dot-emerald animate-pulse'
                  : model?.model_mode === 'partial'
                  ? 'port-dot-gold'
                  : 'port-dot-cyan'
              }`} />
              <span className="text-[11px] font-mono font-bold uppercase tracking-wider text-white">
                {model?.model_mode === 'extracted'
                  ? '● EXTRACTED MODEL (100% Plan Geometry)'
                  : model?.model_mode === 'partial'
                  ? '▲ PARTIAL MODEL (Plan Framing + Inferred Height)'
                  : 'ℹ DEMO BENCHMARK (Multi-Storey Standard)'}
              </span>
            </div>

            {/* Material Explorer Category Filter */}
            <div className="aurora-card border border-white/[0.12] rounded-xl px-2 py-1 flex items-center space-x-1 shadow-lg font-mono text-[10px]">
              <span className="text-slate-400 font-bold px-1.5">Materials:</span>
              {[
                { id: 'all', label: 'All', dot: 'bg-white' },
                { id: 'concrete', label: 'Concrete', dot: 'bg-slate-400' },
                { id: 'steel', label: 'Steel', dot: 'bg-sky-400' },
                { id: 'glass', label: 'Glass', dot: 'bg-cyan-300' },
                { id: 'brick', label: 'Brick', dot: 'bg-amber-600' },
                { id: 'timber', label: 'Timber', dot: 'bg-amber-400' },
              ].map((m) => (
                <button
                  key={m.id}
                  onClick={() => setSelectedMaterialFilter(m.id)}
                  className={`flex items-center space-x-1 px-2.5 py-1 rounded-lg font-bold transition-all cursor-pointer ${
                    selectedMaterialFilter === m.id
                      ? 'bg-cyan-500/25 text-cyan-200 border border-cyan-400/50 shadow-[0_0_8px_rgba(0,210,238,0.25)]'
                      : 'text-slate-400 hover:text-white hover:bg-white/[0.05] border border-transparent'
                  }`}
                >
                  <span className={`w-1.5 h-1.5 rounded-full ${m.dot}`} />
                  <span>{m.label}</span>
                  {model?.material_distribution?.[m.id] ? <span className="opacity-70">({model.material_distribution[m.id]})</span> : ''}
                </button>
              ))}

              <button
                onClick={() => setIsolateMaterial(!isolateMaterial)}
                className={`ml-1 px-2.5 py-1 rounded-lg font-bold transition-all border cursor-pointer ${
                  isolateMaterial
                    ? 'bg-amber-500/25 border-amber-400 text-amber-200 shadow-[0_0_8px_rgba(245,158,11,0.3)]'
                    : 'border-white/[0.1] text-slate-400 hover:text-white'
                }`}
                title="Isolate selected material and hide other categories"
              >
                {isolateMaterial ? 'Isolated' : 'Isolate'}
              </button>
            </div>
          </div>

          {/* Floating Vertical Canvas Toolbar Spine (Matching Studio Reference) */}
          <div className="absolute top-4 right-4 z-20 studio-vertical-spine flex flex-col items-center space-y-1 shadow-2xl">
            <button
              onClick={() => handleZoom(-4)}
              className="w-8 h-8 rounded-xl flex items-center justify-center text-slate-300 hover:text-white hover:bg-white/[0.08] transition-all cursor-pointer"
              title="Zoom In (+)"
            >
              <Plus className="w-4 h-4" />
            </button>
            <button
              onClick={() => handleZoom(4)}
              className="w-8 h-8 rounded-xl flex items-center justify-center text-slate-300 hover:text-white hover:bg-white/[0.08] transition-all cursor-pointer"
              title="Zoom Out (-)"
            >
              <Minus className="w-4 h-4" />
            </button>
            <div className="w-4 h-[1px] bg-white/[0.08] my-0.5" />
            <button
              onClick={handleToggleWireframe}
              className={`w-8 h-8 rounded-xl flex items-center justify-center transition-all cursor-pointer ${
                wireframeVisible
                  ? 'bg-cyan-500/25 text-cyan-300 border border-cyan-400/40 shadow-sm'
                  : 'text-slate-400 hover:text-white hover:bg-white/[0.08]'
              }`}
              title="Toggle Component Wireframes"
            >
              <Grid3X3 className="w-4 h-4" />
            </button>
            <button
              onClick={handleResetCamera}
              className="w-8 h-8 rounded-xl flex items-center justify-center text-slate-300 hover:text-white hover:bg-white/[0.08] transition-all cursor-pointer"
              title="Reset View Perspective"
            >
              <Eye className="w-4 h-4" />
            </button>
            <button
              onClick={handleFocusSelected}
              disabled={!selectedComp}
              className="w-8 h-8 rounded-xl flex items-center justify-center disabled:opacity-30 text-slate-300 hover:text-white hover:bg-white/[0.08] transition-all cursor-pointer"
              title={selectedComp ? `Focus on ${selectedComp.id}` : 'Select a component to focus'}
            >
              <Focus className="w-4 h-4" />
            </button>
            <div className="w-4 h-[1px] bg-white/[0.08] my-0.5" />
            <button
              onClick={handleCaptureSnapshot}
              className="w-8 h-8 rounded-xl flex items-center justify-center text-slate-300 hover:text-white hover:bg-white/[0.08] transition-all cursor-pointer"
              title="Download Viewport Snapshot"
            >
              <Camera className="w-4 h-4" />
            </button>
          </div>

          {/* Floating Bottom Studio Dock (Matching Studio Reference Bottom Control Bar) */}
          <div className="absolute bottom-6 left-1/2 -translate-x-1/2 z-20 studio-bottom-dock flex items-center space-x-3 shadow-2xl font-mono text-[11px]">
            <div className="flex items-center space-x-1">
              {[
                { id: 'all' as const, label: 'All Floors' },
                { id: 0 as const, label: 'L0 Ground' },
                { id: 1 as const, label: 'L1 Floor' },
                { id: 2 as const, label: 'L2 Upper' },
                { id: 3 as const, label: 'L3 Roof' },
              ].map((f) => (
                <button
                  key={f.id}
                  onClick={() => setSelectedFloor(f.id)}
                  className={`px-3 py-1.5 rounded-full text-[11px] font-bold transition-all cursor-pointer ${
                    selectedFloor === f.id
                      ? 'studio-btn-white'
                      : 'text-slate-400 hover:text-white hover:bg-white/[0.06]'
                  }`}
                >
                  {f.label}
                </button>
              ))}
            </div>

            <div className="h-4 w-[1px] bg-white/[0.12]" />

            <div className="flex items-center space-x-2 px-1">
              <Layers className="w-3.5 h-3.5 text-cyan-400" />
              <span className="text-[10px] text-slate-300 uppercase font-bold tracking-wider">Explode</span>
              <input
                type="range"
                min="0"
                max="1"
                step="0.05"
                value={explodeFactor}
                onChange={(e) => setExplodeFactor(parseFloat(e.target.value))}
                className="w-20 accent-cyan-400 cursor-pointer"
                title="Axonometric floor explosion"
              />
              <span className="text-[10px] text-cyan-300 font-bold w-7 text-right">
                {Math.round(explodeFactor * 100)}%
              </span>
            </div>
          </div>

          <div ref={mountRef} className="w-full h-full" />

          {/* Interactive Legend Depending on Active Mode */}
          <div className="absolute bottom-4 left-4 liquid-glass-elevated rounded-2xl p-4 text-[11px] font-mono space-y-2 pointer-events-none select-none max-w-md shadow-2xl">
            {mainMode === 'twin' && (
              <>
                <div className="text-[10px] text-cyan-300 uppercase tracking-wider font-bold mb-1 flex items-center space-x-1.5">
                  <span className="w-1.5 h-1.5 rounded-full bg-cyan-400" />
                  <span>3D Digital Twin Material & Defect Key</span>
                </div>
                <div className="grid grid-cols-2 gap-x-4 gap-y-1.5 text-slate-300">
                  <span className="flex items-center space-x-2">
                    <span className="w-2.5 h-2.5 rounded bg-slate-400 inline-block shadow-[0_0_6px_rgba(148,163,184,0.4)]" />
                    <span>Concrete (M25/M30)</span>
                  </span>
                  <span className="flex items-center space-x-2">
                    <span className="w-2.5 h-2.5 rounded bg-sky-500 inline-block shadow-[0_0_6px_rgba(14,165,233,0.5)]" />
                    <span>Steel (A992)</span>
                  </span>
                  <span className="flex items-center space-x-2">
                    <span className="w-2.5 h-2.5 rounded bg-amber-700 inline-block shadow-[0_0_6px_rgba(180,83,9,0.5)]" />
                    <span>Brick (Clay Masonry)</span>
                  </span>
                  <span className="flex items-center space-x-2">
                    <span className="w-2.5 h-2.5 rounded bg-amber-500 inline-block shadow-[0_0_6px_rgba(217,119,6,0.5)]" />
                    <span>Timber (Glulam)</span>
                  </span>
                  <span className="flex items-center space-x-2">
                    <span className="w-2.5 h-2.5 rounded bg-cyan-400/60 border border-cyan-300 inline-block shadow-[0_0_6px_rgba(56,189,248,0.4)]" />
                    <span>Glass Curtain Wall</span>
                  </span>
                  <span className="flex items-center space-x-2">
                    <span className="w-2.5 h-2.5 rounded bg-rose-500 inline-block shadow-[0_0_8px_rgba(244,63,94,0.6)]" />
                    <span>Detected Discrepancy</span>
                  </span>
                </div>
              </>
            )}

            {mainMode === 'revisions' && (
              <>
                <div className="text-[10px] text-amber-300 uppercase tracking-wider font-bold mb-1 flex items-center space-x-1.5">
                  <GitCompare className="w-3.5 h-3.5" />
                  <span>Revision Intelligence Differential Key</span>
                </div>
                <div className="grid grid-cols-2 gap-2 text-slate-300">
                  <span className="flex items-center space-x-2">
                    <span className="w-2.5 h-2.5 rounded bg-emerald-500 inline-block shadow-[0_0_8px_rgba(16,185,129,0.5)]" />
                    <span>Added in Rev B</span>
                  </span>
                  <span className="flex items-center space-x-2">
                    <span className="w-2.5 h-2.5 rounded bg-amber-500 inline-block shadow-[0_0_8px_rgba(245,158,11,0.5)]" />
                    <span>Modified / Respecified</span>
                  </span>
                  <span className="flex items-center space-x-2">
                    <span className="w-2.5 h-2.5 rounded bg-purple-500 inline-block shadow-[0_0_8px_rgba(168,85,247,0.5)]" />
                    <span>Impacted Downstream</span>
                  </span>
                  <span className="flex items-center space-x-2">
                    <span className="w-2.5 h-2.5 rounded bg-slate-700 inline-block" />
                    <span>Unchanged Elements</span>
                  </span>
                </div>
              </>
            )}

            {mainMode === 'whatif' && (
              <>
                <div className="text-[10px] text-purple-300 uppercase tracking-wider font-bold mb-1 flex items-center space-x-1.5">
                  <Sliders className="w-3.5 h-3.5" />
                  <span>What-If Scenario Key</span>
                </div>
                <div className="grid grid-cols-2 gap-2 text-slate-300">
                  <span className="flex items-center space-x-2">
                    <span className="w-2.5 h-2.5 rounded bg-amber-500 inline-block shadow-[0_0_8px_rgba(245,158,11,0.5)]" />
                    <span>Scenario Target Element</span>
                  </span>
                  <span className="flex items-center space-x-2">
                    <span className="w-2.5 h-2.5 rounded bg-purple-500 inline-block shadow-[0_0_8px_rgba(168,85,247,0.5)]" />
                    <span>Cascaded Impact Member</span>
                  </span>
                </div>
              </>
            )}

            <p className="text-[10px] text-slate-400 pt-1.5 border-t border-white/[0.08]">
              Drag to orbit 360° · Scroll to zoom · Click any component in model to inspect
            </p>
          </div>

          {/* Whole-Building Commercial & BOQ Totals Card (Bottom-Right of Canvas) */}
          {model?.boq_totals && (
            <div className="absolute bottom-6 right-6 aurora-card p-3.5 text-xs font-mono select-none shadow-2xl border border-white/[0.1] max-w-[260px] animate-in fade-in slide-in-from-bottom-2 duration-200">
              <div className="text-[10px] text-slate-400 uppercase tracking-wider font-bold flex items-center justify-between pb-2 border-b border-white/[0.08]">
                <span className="flex items-center space-x-1.5">
                  <span className="port-dot port-dot-emerald animate-pulse" />
                  <span>BOQ Summary</span>
                </span>
                <span className="text-emerald-300 font-extrabold text-sm font-mono tracking-tight">
                  ${Math.round(model.boq_totals.total_specified_cost_usd).toLocaleString()}
                </span>
              </div>
              <div className="grid grid-cols-2 gap-x-2.5 gap-y-1.5 text-[11px] text-slate-300 pt-2">
                <div className="bg-black/40 p-1.5 rounded-lg border border-white/[0.05]">
                  <span className="text-slate-400 text-[9px] block uppercase">Concrete</span>
                  <span className="font-bold text-white text-xs">{model.boq_totals.total_concrete_m3} m³</span>
                </div>
                <div className="bg-black/40 p-1.5 rounded-lg border border-white/[0.05]">
                  <span className="text-slate-400 text-[9px] block uppercase">Rebar Steel</span>
                  <span className="font-bold text-white text-xs">{model.boq_totals.total_rebar_tonnes} T</span>
                </div>
                <div className="bg-black/40 p-1.5 rounded-lg border border-white/[0.05]">
                  <span className="text-slate-400 text-[9px] block uppercase">CO₂e</span>
                  <span className="font-bold text-cyan-300 text-xs">{Math.round(model.boq_totals.total_embodied_carbon_kg / 1000)} T</span>
                </div>
                <div className="bg-black/40 p-1.5 rounded-lg border border-white/[0.05]">
                  <span className="text-slate-400 text-[9px] block uppercase">Exposure</span>
                  <span className="font-bold text-rose-400 text-xs">${Math.round(model.boq_totals.estimated_rework_exposure_usd).toLocaleString()}</span>
                </div>
              </div>
            </div>
          )}
        </div>

        {/* =========================================================================
            RIGHT STUDIO PANEL (CONTEXT-AWARE PER ACTIVE MODE)
            ========================================================================= */}
        <div className="aurora-card border-l border-white/[0.08] p-4 pb-24 h-full min-h-0 max-h-full overflow-y-auto overscroll-contain space-y-4 font-sans select-text scrollbar-thin">
          {/* MODE 1: 3D DIGITAL TWIN COMPONENT INSPECTOR */}
          {mainMode === 'twin' && selectedComp && (
            <>
              <div className="border-b border-white/[0.08] pb-3 aurora-header-glow pt-1">
                <div className="flex items-center justify-between">
                  <span className="glass-badge bg-cyan-500/15 border-cyan-400/30 text-cyan-300">
                    {selectedComp.type.toUpperCase()} · {selectedComp.floor_name}
                  </span>
                  {selectedComp.has_defect && (
                    <span className="glass-badge bg-rose-500/20 border-rose-500/40 text-rose-300 flex items-center space-x-1 shadow-[0_0_10px_rgba(244,63,94,0.2)]">
                      <AlertTriangle className="w-3 h-3 text-rose-400" />
                      <span>Discrepancy</span>
                    </span>
                  )}
                </div>
                <h2 className="text-base font-bold text-white mt-2 font-mono tracking-wide">{selectedComp.id}</h2>
                <p className="text-xs text-slate-400 mt-0.5">{selectedComp.label}</p>
              </div>

              {/* Material & Specification Intelligence Panel */}
              <div className="liquid-glass-subtle rounded-xl p-3 text-xs space-y-1.5 font-mono border border-cyan-500/20">
                <div className="text-[10px] text-cyan-400 uppercase tracking-wider font-bold mb-1 flex items-center justify-between">
                  <span>Material & Specification Intelligence</span>
                  <span className={`px-1.5 py-0.5 rounded text-[9px] font-bold ${
                    selectedComp.mapping_status === 'VERIFIED'
                      ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-400/30'
                      : 'bg-amber-500/20 text-amber-300 border border-amber-400/30'
                  }`}>
                    {selectedComp.mapping_status || 'VERIFIED'}
                  </span>
                </div>
                <div className="grid grid-cols-2 gap-2 text-[11px] pt-1">
                  <div>
                    <span className="text-slate-400 block text-[10px]">Material Category</span>
                    <span className="text-white font-bold capitalize">{selectedComp.material_category || 'Concrete'}</span>
                  </div>
                  <div>
                    <span className="text-slate-400 block text-[10px]">Specified Grade</span>
                    <span className="text-cyan-300 font-bold">{selectedComp.specified_material}</span>
                  </div>
                  <div>
                    <span className="text-slate-400 block text-[10px]">Fire Resistance</span>
                    <span className="text-white font-bold">{selectedComp.fire_rating_hours || 2.0} Hours</span>
                  </div>
                  <div>
                    <span className="text-slate-400 block text-[10px]">Governing Spec</span>
                    <span className="text-slate-200 text-[10px] truncate block">{selectedComp.specification_clause}</span>
                  </div>
                </div>
              </div>

              {/* Provenance & Schedule Source */}
              <div className="liquid-glass-subtle rounded-xl p-3 text-xs space-y-1.5 font-mono">
                <div className="text-[10px] text-slate-400 uppercase tracking-wider font-bold mb-1">
                  Document Provenance & Spec
                </div>
                <div className="text-slate-300">
                  <span className="text-slate-400">2D Source:</span> {selectedComp.dimension_source.plan_2d}
                </div>
                <div className="text-slate-300">
                  <span className="text-slate-400">Elevation:</span> {selectedComp.dimension_source.height_or_depth_source}
                </div>
                <div className="text-slate-300">
                  <span className="text-slate-400">Material Grade:</span>{' '}
                  <span className="text-cyan-300 font-bold">{selectedComp.specified_material}</span>
                </div>
                <div className="text-slate-300">
                  <span className="text-slate-400">Clause:</span> {selectedComp.specification_clause}
                </div>
              </div>

              {/* Defect Alert Card */}
              {selectedComp.has_defect && (
                <div className="bg-rose-500/15 border border-rose-500/35 rounded-xl p-3.5 text-xs space-y-1 shadow-[0_4px_16px_rgba(244,63,94,0.15)]">
                  <div className="flex items-center space-x-2 text-rose-300 font-bold font-mono">
                    <FileWarning className="w-4 h-4 text-rose-400" />
                    <span>Drawing vs Schedule Mismatch</span>
                  </div>
                  <p className="text-slate-200 text-xs leading-relaxed font-mono">{selectedComp.defect_summary}</p>
                </div>
              )}

              {/* BOQ Takeoff Linkage */}
              <div className="liquid-glass-subtle rounded-xl p-3 text-xs space-y-2 font-mono">
                <div className="text-[10px] text-slate-400 uppercase tracking-wider font-bold flex items-center justify-between">
                  <span>Linked BOQ Item</span>
                  <span className="text-cyan-300">{selectedComp.boq_item_id}</span>
                </div>
                <div className="grid grid-cols-2 gap-2 text-slate-300">
                  <div>
                    <span className="text-slate-400">Volume:</span> {selectedComp.boq_quantity_m3} m³
                  </div>
                  <div>
                    <span className="text-slate-400">Rebar:</span> {selectedComp.rebar_kg} kg
                  </div>
                  <div>
                    <span className="text-slate-400">Unit Cost:</span> ${selectedComp.boq_unit_rate_usd}/m³
                  </div>
                  <div>
                    <span className="text-slate-400">Line Total:</span> ${selectedComp.boq_total_cost_usd}
                  </div>
                </div>
              </div>

              {/* Quick Jump to Simulator */}
              <button
                onClick={() => setMainMode('whatif')}
                className="w-full glass-btn-primary font-mono text-xs font-bold py-2.5 rounded-xl flex items-center justify-center space-x-2 shadow-lg"
              >
                <Sliders className="w-3.5 h-3.5" />
                <span>Simulate Construction Change on {selectedComp.id}</span>
              </button>
            </>
          )}

          {/* MODE 2: REVISION INTELLIGENCE DIFFERENTIAL STUDIO */}
          {mainMode === 'revisions' && (
            <div className="space-y-4 pb-20">
              <div className="border-b border-white/[0.08] pb-3 aurora-header-glow pt-1">
                <span className="glass-badge bg-amber-500/20 border-amber-500/40 text-amber-300 flex items-center space-x-1 w-max">
                  <GitCompare className="w-3 h-3 text-amber-400" />
                  <span>Revision Intelligence</span>
                </span>
                <div className="flex items-center justify-between mt-2">
                  <h2 className="text-base font-bold text-white font-mono">Rev A (Tender) ↔ Rev B (Addendum)</h2>
                  <div className="flex items-center space-x-1">
                    <span className="presence-tag presence-tag-gold">Paul</span>
                    <span className="presence-tag presence-tag-cyan">Kate</span>
                  </div>
                </div>
                <p className="text-xs text-slate-400 mt-0.5 font-mono">
                  Autonomous 3D change detection & downstream impact propagation
                </p>
              </div>

              {revisionDiff ? (
                <>
                  {/* Summary Metric Pills */}
                  <div className="grid grid-cols-3 gap-2 text-center font-mono">
                    <div className="liquid-glass-subtle p-2 rounded-xl border-emerald-500/30">
                      <div className="text-[10px] text-emerald-400 font-bold uppercase">Added</div>
                      <div className="text-base font-bold text-white mt-0.5">{revisionDiff.added_components.length}</div>
                    </div>
                    <div className="liquid-glass-subtle p-2 rounded-xl border-amber-500/30">
                      <div className="text-[10px] text-amber-400 font-bold uppercase">Modified</div>
                      <div className="text-base font-bold text-white mt-0.5">{revisionDiff.modified_components.length}</div>
                    </div>
                    <div className="liquid-glass-subtle p-2 rounded-xl border-purple-500/30">
                      <div className="text-[10px] text-purple-400 font-bold uppercase">Impacted</div>
                      <div className="text-base font-bold text-white mt-0.5">{revisionDiff.propagated_impacts.length}</div>
                    </div>
                  </div>

                  {/* Summary Narrative */}
                  <div className="liquid-glass-subtle rounded-xl p-3 text-xs font-mono text-slate-300 leading-relaxed border-l-2 border-amber-400">
                    {revisionDiff.summary}
                  </div>

                  {/* Modified Components List */}
                  <div className="space-y-2">
                    <div className="text-[10px] font-mono uppercase text-slate-400 font-bold">
                      Detected Member Revisions ({revisionDiff.modified_components.length})
                    </div>
                    {revisionDiff.modified_components.map((m) => (
                      <div
                        key={m.component_id}
                        onClick={() => {
                          const target = model?.components.find((c) => c.id === m.component_id);
                          if (target) setSelectedComp(target);
                        }}
                        className={`p-3 rounded-xl border text-xs font-mono cursor-pointer transition-all ${
                          selectedComp?.id === m.component_id
                            ? 'bg-amber-500/20 border-amber-400/60 shadow-md'
                            : 'liquid-glass-subtle hover:border-white/20'
                        }`}
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-bold text-amber-300">{m.component_id}</span>
                          <span className="text-[10px] text-slate-400">{m.floor}</span>
                        </div>
                        <div className="text-[11px] text-slate-300 mt-1">{m.delta_note}</div>
                        <div className="text-[10px] text-slate-400 mt-1 border-t border-white/[0.06] pt-1 flex justify-between">
                          <span>{m.drawing_ref}</span>
                          <span className="text-rose-400 font-bold">Rework Exp: ${m.rework_exposure_usd}</span>
                        </div>
                      </div>
                    ))}
                  </div>

                  {/* Propagated Impacts on Downstream Slabs & Columns */}
                  <div className="space-y-2">
                    <div className="text-[10px] font-mono uppercase text-purple-300 font-bold flex items-center space-x-1.5">
                      <ShieldAlert className="w-3.5 h-3.5 text-purple-400" />
                      <span>Propagated Downstream Impacts</span>
                    </div>
                    {revisionDiff.propagated_impacts.map((imp, i) => (
                      <div key={i} className="liquid-glass-elevated border-purple-400/30 p-3 rounded-xl text-xs font-mono space-y-1">
                        <div className="flex items-center justify-between text-purple-200 font-bold">
                          <span>Target: {imp.target_component}</span>
                          <span className="text-[9px] uppercase px-1.5 py-0.5 rounded bg-purple-500/20 border border-purple-500/40">
                            {imp.impact_type}
                          </span>
                        </div>
                        <p className="text-[11px] text-slate-300 leading-relaxed">{imp.consequence}</p>
                        <div className="text-[10px] text-amber-300/90 pt-1 border-t border-white/[0.06]">
                          Action: {imp.action_required}
                        </div>
                      </div>
                    ))}
                  </div>
                </>
              ) : (
                <div className="text-center p-6 text-slate-400 text-xs">Loading revision diff...</div>
              )}
            </div>
          )}

          {/* MODE 3: WHAT-IF CONSTRUCTION SIMULATOR STUDIO */}
          {mainMode === 'whatif' && selectedComp && (
            <div className="space-y-4 pb-20">
              <div className="border-b border-white/[0.08] pb-3 aurora-header-glow pt-1">
                <span className="glass-badge bg-purple-500/20 border-purple-500/40 text-purple-300 flex items-center space-x-1 w-max">
                  <Sliders className="w-3 h-3 text-purple-400" />
                  <span>Construction Simulator</span>
                </span>
                <div className="flex items-center justify-between mt-2">
                  <h2 className="text-base font-bold text-white font-mono">
                    What-If: {selectedComp.id} ({selectedComp.label})
                  </h2>
                  <span className="presence-tag presence-tag-pink">Mario</span>
                </div>
                <p className="text-xs text-slate-400 mt-0.5 font-mono">
                  Predict engineering, code & commercial consequences of site changes
                </p>
              </div>

              {/* Action Selector */}
              <div className="space-y-2">
                <label className="text-[10px] font-mono text-slate-400 uppercase font-bold">Change Action:</label>
                <div className="grid grid-cols-2 gap-1.5 font-mono text-xs">
                  <button
                    onClick={() => setWhatIfAction('modify_dimensions')}
                    className={`p-2 rounded-xl border text-center font-bold transition-all ${
                      whatIfAction === 'modify_dimensions'
                        ? 'bg-purple-500/20 border-purple-400 text-purple-200 shadow-sm'
                        : 'glass-btn text-slate-400'
                    }`}
                  >
                    Alter Depth
                  </button>
                  <button
                    onClick={() => setWhatIfAction('substitute_material')}
                    className={`p-2 rounded-xl border text-center font-bold transition-all ${
                      whatIfAction === 'substitute_material'
                        ? 'bg-purple-500/20 border-purple-400 text-purple-200 shadow-sm'
                        : 'glass-btn text-slate-400'
                    }`}
                  >
                    Material Mix
                  </button>
                </div>
              </div>

              {/* Action Parameters */}
              {whatIfAction === 'modify_dimensions' && (
                <div className="liquid-glass-subtle p-3 rounded-xl space-y-2 font-mono text-xs">
                  <div className="flex justify-between items-center text-slate-300">
                    <span>Specified Depth:</span>
                    <span className="font-bold">{Math.round(selectedComp.height * 1000)} mm</span>
                  </div>
                  <div className="space-y-1">
                    <div className="flex justify-between text-slate-400 text-[11px]">
                      <span>Proposed Depth:</span>
                      <span className="text-amber-300 font-bold">{proposedDepthMm} mm</span>
                    </div>
                    <input
                      type="range"
                      min="300"
                      max="700"
                      step="25"
                      value={proposedDepthMm}
                      onChange={(e) => setProposedDepthMm(parseInt(e.target.value))}
                      className="w-full accent-amber-400 cursor-pointer"
                    />
                    <div className="flex justify-between text-[9px] text-slate-500">
                      <span>300 mm (Extreme Shallow)</span>
                      <span>700 mm (Deep Girder)</span>
                    </div>
                  </div>
                </div>
              )}

              {whatIfAction === 'substitute_material' && (
                <div className="liquid-glass-subtle p-3 rounded-xl space-y-2 font-mono text-xs">
                  <div className="flex justify-between text-slate-300">
                    <span>Specified Mix:</span>
                    <span className="font-bold text-cyan-300">{selectedComp.specified_material}</span>
                  </div>
                  <div className="grid grid-cols-3 gap-1.5 pt-1">
                    {['M20', 'M25', 'M30'].map((g) => (
                      <button
                        key={g}
                        onClick={() => setProposedMaterial(g)}
                        className={`py-1.5 rounded-lg border text-xs font-bold ${
                          proposedMaterial === g
                            ? 'bg-cyan-500/25 border-cyan-400 text-cyan-100 shadow-sm'
                            : 'glass-btn text-slate-400'
                        }`}
                      >
                        {g}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {/* Run Simulator Button */}
              <button
                onClick={handleRunWhatIfSimulation}
                disabled={simulating}
                className="w-full studio-btn-generate font-mono text-xs font-bold py-2.5 rounded-full flex items-center justify-center space-x-2 shadow-lg cursor-pointer transition-all disabled:opacity-50"
              >
                <Sliders className="w-3.5 h-3.5" />
                <span>{simulating ? 'Simulating Differential Physics...' : 'Simulate Change & Propagate Impacts'}</span>
              </button>

              {/* What-If Output Card */}
              {whatIfResult && (
                <div className="liquid-glass-elevated border-purple-400/40 rounded-2xl p-4 space-y-3 font-mono text-xs animate-in fade-in shadow-2xl">
                  <div className="flex items-center justify-between">
                    <span className="text-purple-300 font-bold uppercase tracking-wider text-[11px]">
                      Consequence Assessment
                    </span>
                    <span
                      className={`text-[10px] font-bold px-2 py-0.5 rounded-full uppercase border ${
                        whatIfResult.risk_rating === 'critical'
                          ? 'bg-rose-500/20 text-rose-300 border-rose-500/50'
                          : whatIfResult.risk_rating === 'high'
                          ? 'bg-amber-500/20 text-amber-300 border-amber-500/50'
                          : 'bg-emerald-500/20 text-emerald-300 border-emerald-500/50'
                      }`}
                    >
                      {whatIfResult.risk_rating} Risk
                    </span>
                  </div>

                  {/* Financial & Material Leakage */}
                  <div className="grid grid-cols-2 gap-2 text-[11px]">
                    <div className="liquid-glass-subtle p-2.5 rounded-xl">
                      <div className="text-[10px] text-slate-400 uppercase">Cost Delta</div>
                      <div className="font-bold text-white mt-0.5">
                        ${whatIfResult.boq_leakage.material_cost_delta_usd}
                      </div>
                    </div>
                    <div className="liquid-glass-subtle p-2.5 rounded-xl">
                      <div className="text-[10px] text-slate-400 uppercase">Rework Exposure</div>
                      <div className="font-bold text-rose-400 mt-0.5">
                        ${Math.round(whatIfResult.boq_leakage.potential_rework_exposure_usd).toLocaleString()}
                      </div>
                    </div>
                  </div>

                  {/* Structural Consequences */}
                  <div className="space-y-1">
                    <div className="text-[10px] uppercase text-slate-300 font-bold">Engineering Consequences:</div>
                    <ul className="text-[11px] text-slate-300 space-y-1 pl-4 list-disc leading-relaxed">
                      {whatIfResult.structural_consequences.map((sc, i) => (
                        <li key={i}>{sc}</li>
                      ))}
                    </ul>
                  </div>

                  {/* Code Violations */}
                  {whatIfResult.code_compliance_flags.length > 0 && (
                    <div className="space-y-1">
                      <div className="text-[10px] uppercase text-rose-400 font-bold">Code Compliance Breaches:</div>
                      <ul className="text-[11px] text-rose-300 space-y-1 pl-4 list-disc leading-relaxed">
                        {whatIfResult.code_compliance_flags.map((cf, i) => (
                          <li key={i}>{cf}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {/* Downstream Connected Members */}
                  <div className="space-y-1.5 pt-2 border-t border-white/[0.08]">
                    <div className="text-[10px] uppercase text-purple-300 font-bold">
                      Downstream Affected Members ({whatIfResult.affected_components.length}):
                    </div>
                    <div className="flex flex-wrap gap-1">
                      {whatIfResult.affected_components.map((cid) => (
                        <span
                          key={cid}
                          className="px-2 py-0.5 rounded-lg bg-purple-500/20 border border-purple-500/40 text-purple-200 text-[10px]"
                        >
                          {cid}
                        </span>
                      ))}
                    </div>
                  </div>

                  {/* Required Sign-Offs */}
                  <div className="space-y-1 pt-2 border-t border-white/[0.08]">
                    <div className="text-[10px] uppercase text-amber-300 font-bold">Required Professional Signoffs:</div>
                    <ul className="text-[10px] text-amber-200/90 space-y-0.5 pl-4 list-disc">
                      {whatIfResult.required_approvals.map((ap, i) => (
                        <li key={i}>{ap}</li>
                      ))}
                    </ul>
                  </div>

                  <p className="text-[9px] text-slate-400 italic pt-1 border-t border-white/[0.08]">
                    {whatIfResult.disclaimer}
                  </p>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
