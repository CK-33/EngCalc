"""Backend FastAPI do EngCalc — Fase 3 (M17).

Expõe o núcleo Python já auditado (`project_model`, `project_engine` e
`project_protection`) como API JSON tipada para o workbench React/SVG:
- GET  /health
- GET  /api/demo
- POST /api/validate
- POST /api/recalculate
- POST /api/safety

Os handlers `handle_*` são funções puras testáveis sem servidor HTTP ativo.
"""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

from api.bt_service import (
    handle_bt_conductor,
    handle_bt_motor_start,
    handle_bt_protection,
    handle_bt_voltage_drop,
)
from api.dependency_service import compute_invalidated_modules
from api.mt_service import (
    handle_mt_conductor,
    handle_mt_protection,
    handle_mt_voltage_drop,
)
from engcalc.project_engine import recalculate_project
from engcalc.project_model import (
    SCHEMA_VERSION,
    Project,
    ProjectValidationError,
    aggregate_bus_loads,
    build_demo_industrial_project,
    validate_project,
)
from engcalc.project_protection import GridSafetyParams, evaluate_project_safety

_DATA_DIR = Path(__file__).resolve().parent.parent / "data"
_DEFAULT_BT_CSV = _DATA_DIR / "cabo_bt_prysmian_b1_pvc.csv"
_DEFAULT_MT_CSV = _DATA_DIR / "cabo_mt_nbr14039_tab28_cu.csv"


def handle_health() -> dict[str, str]:
    """Retorna metadados de disponibilidade da API."""
    return {
        "status": "ok",
        "schema_version": SCHEMA_VERSION,
        "module": "M17",
    }


def handle_demo() -> dict[str, Any]:
    """Retorna a planta industrial demonstrativa + agregação P + jQ."""
    proj = build_demo_industrial_project()
    loads = aggregate_bus_loads(proj)
    return {
        "project": proj.to_dict(),
        "bus_loads": {k: asdict(v) for k, v in loads.items()},
    }


def handle_validate(project_payload: dict[str, Any]) -> dict[str, Any]:
    """Valida integridade estrutural e referencial de um projeto JSON."""
    try:
        proj = Project.from_dict(project_payload)
    except (KeyError, TypeError, ValueError, ProjectValidationError) as exc:
        return {"valid": False, "errors": [str(exc)]}
    errs = validate_project(proj)
    return {"valid": len(errs) == 0, "errors": errs}


def handle_recalculate(
    project_payload: dict[str, Any],
    *,
    force: bool = False,
    bt_csv_path: str | Path = _DEFAULT_BT_CSV,
    mt_csv_path: str | Path = _DEFAULT_MT_CSV,
    bt_drop_limit_pct: float = 4.0,
    mt_drop_limit_pct: float = 5.0,
) -> dict[str, Any]:
    """Executa recálculo incremental em cascata (M15)."""
    proj = Project.from_dict(project_payload)
    rep = recalculate_project(
        proj,
        force=force,
        bt_csv_path=bt_csv_path,
        mt_csv_path=mt_csv_path,
        bt_drop_limit_pct=bt_drop_limit_pct,
        mt_drop_limit_pct=mt_drop_limit_pct,
    )
    return {
        "project": rep.project.to_dict(),
        "bus_loads": {k: asdict(v) for k, v in rep.bus_loads.items()},
        "circuit_reports": [asdict(r) for r in rep.circuit_reports],
        "recalculated_ids": list(rep.recalculated_ids),
        "skipped_fresh_ids": list(rep.skipped_fresh_ids),
        "overall_status": rep.overall_status,
    }


def handle_safety(
    project_payload: dict[str, Any],
    safety_params: dict[str, Any] | None = None,
    iz_corr_map: dict[str, float] | None = None,
) -> dict[str, Any]:
    """Executa varredura de partida (1.3) e proteção/curto (1.4/2.3) (M16)."""
    proj = Project.from_dict(project_payload)
    cfg = GridSafetyParams(**(safety_params or {}))
    eff_iz_map = iz_corr_map
    if eff_iz_map is None:
        calc_rep = recalculate_project(
            proj,
            bt_csv_path=_DEFAULT_BT_CSV,
            mt_csv_path=_DEFAULT_MT_CSV,
        )
        eff_iz_map = {
            r.circuit_id: float(r.summary["iz_corr_a"])
            for r in calc_rep.circuit_reports
            if isinstance(r.summary.get("iz_corr_a"), (int, float))
        }
    rep = evaluate_project_safety(proj, cfg, iz_corr_map=eff_iz_map)
    return {
        "bus_loads": {k: asdict(v) for k, v in rep.bus_loads.items()},
        "circuit_reports": [asdict(r) for r in rep.circuit_reports],
        "overall_status": rep.overall_status,
        "failing_circuit_ids": list(rep.failing_circuit_ids),
        "not_verified_circuit_ids": list(rep.not_verified_circuit_ids),
        "summary_counts": dict(rep.summary_counts),
    }


def create_app() -> Any:
    """Instancia a aplicação FastAPI (importação tardia para leveza)."""
    from fastapi import Body, FastAPI, HTTPException
    from fastapi.middleware.cors import CORSMiddleware

    app = FastAPI(
        title="EngCalc API",
        version="0.17.0",
        description="Backend do Workbench Unifilar EngCalc (BT/MT).",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    def health() -> dict[str, str]:
        return handle_health()

    @app.get("/api/demo")
    def demo() -> dict[str, Any]:
        return handle_demo()

    @app.post("/api/validate")
    def validate(payload: dict[str, Any] = Body(...)) -> dict[str, Any]:
        return handle_validate(payload)

    @app.post("/api/recalculate")
    def recalculate(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        try:
            proj = body.get("project", body)
            force = bool(body.get("force", False))
            return handle_recalculate(proj, force=force)
        except (KeyError, TypeError, ValueError, ProjectValidationError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/safety")
    def safety(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        try:
            proj = body.get("project", body)
            params = body.get("params")
            iz_map = body.get("iz_corr_map")
            return handle_safety(proj, params, iz_map)
        except (KeyError, TypeError, ValueError, ProjectValidationError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/bt/1-1-conductor")
    def bt_conductor(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        try:
            return handle_bt_conductor(body)
        except (KeyError, TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/bt/1-2-voltage-drop")
    def bt_voltage_drop(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        try:
            return handle_bt_voltage_drop(body)
        except (KeyError, TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/bt/1-3-motor-start")
    def bt_motor_start(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        try:
            return handle_bt_motor_start(body)
        except (KeyError, TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/bt/1-4-protection")
    def bt_protection(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        try:
            return handle_bt_protection(body)
        except (KeyError, TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/mt/2-1-conductor")
    def mt_conductor(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        try:
            return handle_mt_conductor(body)
        except (KeyError, TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/mt/2-2-voltage-drop")
    def mt_voltage_drop(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        try:
            return handle_mt_voltage_drop(body)
        except (KeyError, TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/mt/2-3-protection")
    def mt_protection(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        try:
            return handle_mt_protection(body)
        except (KeyError, TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @app.post("/api/dependencies")
    def dependencies(body: dict[str, Any] = Body(...)) -> dict[str, Any]:
        try:
            changed = body.get("changed_fields", [])
            level = str(body.get("level", "BT"))
            return compute_invalidated_modules(changed, level=level)
        except (KeyError, TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    return app


try:
    app = create_app()
except ImportError:
    app = None
