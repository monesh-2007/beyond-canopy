"""FastAPI backend exposing real Phase 1 & Phase 2 outputs.

Strictly label-free: reference_occupancy_isolated.csv is never loaded or served.
Run with:
    uvicorn backend.api.app:app --reload --port 8000
"""

from __future__ import annotations

import json
import hmac
from functools import lru_cache
from pathlib import Path
from typing import Any

import pandas as pd
from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from backend.auth import (
    SESSION_COOKIE_NAME,
    SESSION_TTL_SECONDS,
    AuthConfigurationError,
    clear_login_attempts,
    create_session,
    get_auth_settings,
    is_session_valid,
    revoke_session,
    start_login_attempt,
    verify_password,
)

from backend.config import CLEANED_DATA_DIR, MODEL_READY_DIR, PROJECT_ROOT, REPORTS_DIR
from backend.ranking.audit_ranker import (
    select_sites_knapsack,
    summarize_regions_for_verification,
)

MODELING_DIR = PROJECT_ROOT / "data" / "modeling"
FRONTEND_DIST_DIR = PROJECT_ROOT / "frontend" / "dist"

app = FastAPI(
    title="Ghost Population Intelligence API",
    version="0.2.0",
    description=(
        "Biodiversity intelligence API separating ecological occupancy (psi), "
        "detection probability (p), detection bias, and epistemic uncertainty."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class LoginRequest(BaseModel):
    email: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=1024)


@app.middleware("http")
async def require_authenticated_api(request: Request, call_next):
    path = request.url.path
    if (
        path.startswith("/api/")
        and not path.startswith("/api/auth/")
        and request.method != "OPTIONS"
    ):
        try:
            settings = get_auth_settings()
            authenticated = is_session_valid(
                request.cookies.get(SESSION_COOKIE_NAME), settings
            )
        except AuthConfigurationError as exc:
            return JSONResponse(status_code=503, content={"detail": str(exc)})
        if not authenticated:
            return JSONResponse(
                status_code=401,
                content={"detail": "Authentication required."},
            )
    return await call_next(request)


@app.post("/api/auth/login")
def login(
    payload: LoginRequest, request: Request, response: Response
) -> dict[str, bool]:
    try:
        settings = get_auth_settings()
    except AuthConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    client_ip = request.client.host if request.client else "unknown"
    if not start_login_attempt(settings, client_ip):
        raise HTTPException(
            status_code=429,
            detail="Too many sign-in attempts. Please try again later.",
        )

    try:
        password_matches = verify_password(payload.password, settings.password_hash)
    except AuthConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    if not (
        hmac.compare_digest(payload.email.strip().casefold(), settings.email.casefold())
        and password_matches
    ):
        raise HTTPException(status_code=401, detail="Invalid email or password.")

    session_id, expires_at = create_session(settings)
    clear_login_attempts(settings, client_ip)
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=session_id,
        max_age=SESSION_TTL_SECONDS,
        expires=expires_at,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/api",
    )
    return {"authenticated": True}


@app.get("/api/auth/session")
def auth_session(request: Request) -> dict[str, bool]:
    try:
        settings = get_auth_settings()
        authenticated = is_session_valid(
            request.cookies.get(SESSION_COOKIE_NAME), settings
        )
    except AuthConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return {"authenticated": authenticated}


@app.post("/api/auth/logout", status_code=204)
def logout(request: Request, response: Response) -> None:
    try:
        settings = get_auth_settings()
    except AuthConfigurationError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    revoke_session(request.cookies.get(SESSION_COOKIE_NAME), settings)
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/api",
    )


@lru_cache(maxsize=1)
def _load_artifacts() -> dict[str, Any]:
    """Load real Phase 1 & Phase 2 CSV/JSON artifacts once into memory."""
    required = {
        "sites": CLEANED_DATA_DIR / "sites_clean.csv",
        "species": CLEANED_DATA_DIR / "species_clean.csv",
        "units": MODELING_DIR / "unit_occupancy_estimates.csv",
        "psi_coef": MODELING_DIR / "psi_coefficients.csv",
        "p_coef": MODELING_DIR / "p_coefficients.csv",
        "wave_summary": MODELING_DIR / "wave_decomposition_summary.csv",
        "trajectories": MODELING_DIR / "site_species_trajectories_w0_w3.csv",
        "site_ranking": MODELING_DIR / "site_verification_ranking.csv",
        "observations": MODEL_READY_DIR / "observation_table.csv",
        "dq_report": REPORTS_DIR / "data_quality_report.json",
        "p2_report": REPORTS_DIR / "phase2_modeling_report.json",
    }
    missing = [str(p) for p in required.values() if not p.exists()]
    if missing:
        raise RuntimeError(
            f"Missing required Phase 1/2 artifacts. Run pipelines first: {missing}"
        )

    sites_df = pd.read_csv(required["sites"])[
        ["site_id", "region", "elevation_m", "initial_canopy", "initial_isolation", "audit_cost"]
    ]
    species_df = pd.read_csv(required["species"])[
        ["species_id", "guild", "audio_suitability", "camera_suitability", "conservation_weight"]
    ]

    # Real W3 camera vs audio detection counts per (site_id, species_id)
    obs_w3 = pd.read_csv(
        required["observations"],
        usecols=["site_id", "species_id", "wave", "modality", "reported_detection"],
    )
    obs_w3 = obs_w3.loc[(obs_w3["wave"] == "W3") & (obs_w3["reported_detection"] == 1)].copy()
    mod_pivot = (
        obs_w3.groupby(["site_id", "species_id", "modality"])
        .size()
        .unstack(fill_value=0)
        .reset_index()
    )
    if "camera" not in mod_pivot.columns:
        mod_pivot["camera"] = 0
    if "audio" not in mod_pivot.columns:
        mod_pivot["audio"] = 0
    mod_pivot = mod_pivot.rename(
        columns={"camera": "seen_count_w3", "audio": "heard_count_w3"}
    )[["site_id", "species_id", "seen_count_w3", "heard_count_w3"]]

    trajectories_df = pd.read_csv(required["trajectories"]).merge(
        mod_pivot, on=["site_id", "species_id"], how="left"
    )
    trajectories_df["seen_count_w3"] = trajectories_df["seen_count_w3"].fillna(0).astype(int)
    trajectories_df["heard_count_w3"] = trajectories_df["heard_count_w3"].fillna(0).astype(int)
    trajectories_df["seen_w3"] = trajectories_df["seen_count_w3"] > 0
    trajectories_df["heard_w3"] = trajectories_df["heard_count_w3"] > 0

    # Per-site W3 seen/heard/ghost species lists for the 3D forest scene
    site_mod_lists = (
        trajectories_df.groupby("site_id")
        .apply(
            lambda g: pd.Series(
                {
                    "seen_species_w3": g.loc[g["seen_w3"], "species_id"].tolist(),
                    "heard_species_w3": g.loc[g["heard_w3"], "species_id"].tolist(),
                    "ghost_species_w3": g.loc[
                        g["ecological_status"] == "ghost_candidate_low_detectability",
                        "species_id",
                    ].tolist(),
                }
            ),
            include_groups=False,
        )
        .reset_index()
    )

    site_ranking = (
        pd.read_csv(required["site_ranking"])
        .merge(
            sites_df[["site_id", "elevation_m", "initial_canopy", "initial_isolation"]],
            on="site_id",
            how="left",
        )
        .merge(site_mod_lists, on="site_id", how="left")
    )

    return {
        "sites": sites_df,
        "species": species_df,
        "units": pd.read_csv(required["units"]),
        "psi_coef": pd.read_csv(required["psi_coef"]),
        "p_coef": pd.read_csv(required["p_coef"]),
        "wave_summary": pd.read_csv(required["wave_summary"]),
        "trajectories": trajectories_df,
        "site_ranking": site_ranking,
        "dq_report": json.loads(required["dq_report"].read_text(encoding="utf-8")),
        "p2_report": json.loads(required["p2_report"].read_text(encoding="utf-8")),
    }


@app.get("/api/health")
def health() -> dict[str, Any]:
    data = _load_artifacts()
    return {
        "status": "ok",
        "label_isolation": "STRICTLY_LABEL_FREE",
        "sites_count": int(len(data["sites"])),
        "species_count": int(len(data["species"])),
        "unit_estimates_count": int(len(data["units"])),
    }


@app.get("/api/overview")
def overview() -> dict[str, Any]:
    data = _load_artifacts()
    p2 = data["p2_report"]
    dq = data["dq_report"]
    return {
        "scientific_notice": (
            "Non-detections are never interpreted as confirmed species absence or "
            "extinction. Missing zero-effort records are separated from non-detections."
        ),
        "fit_summary": p2["fit_summary"],
        "wave_summary": data["wave_summary"].to_dict(orient="records"),
        "status_breakdown": p2["w0_to_w3_ecological_status_counts"],
        "species": data["species"].to_dict(orient="records"),
        "warnings": dq["validation"]["warnings"],
    }


@app.get("/api/coefficients")
def coefficients() -> dict[str, Any]:
    data = _load_artifacts()
    return {
        "psi_coefficients": data["psi_coef"].to_dict(orient="records"),
        "p_coefficients": data["p_coef"].to_dict(orient="records"),
    }


@app.get("/api/sites")
def list_sites(region: str | None = Query(default=None)) -> dict[str, Any]:
    data = _load_artifacts()
    df = data["site_ranking"].copy()
    if region and region.upper() != "ALL":
        df = df.loc[df["region"] == region.upper()]
    return {
        "count": int(len(df)),
        "sites": df.to_dict(orient="records"),
    }


@app.get("/api/sites/{site_id}")
def site_detail(site_id: str) -> dict[str, Any]:
    data = _load_artifacts()
    sid = site_id.strip().upper()
    site_row = data["site_ranking"].loc[data["site_ranking"]["site_id"] == sid]
    if site_row.empty:
        raise HTTPException(status_code=404, detail=f"Site '{sid}' not found.")

    site_units = data["units"].loc[data["units"]["site_id"] == sid].sort_values(["species_id", "wave"])
    site_traj = data["trajectories"].loc[data["trajectories"]["site_id"] == sid].sort_values("species_id")

    return {
        "site": site_row.iloc[0].to_dict(),
        "trajectories_w0_w3": site_traj.to_dict(orient="records"),
        "wave_units": site_units.to_dict(orient="records"),
    }


@app.get("/api/ranking")
def dynamic_ranking(
    budget: int = Query(default=40, ge=0, le=500),
    region: str = Query(default="ALL"),
) -> dict[str, Any]:
    """Dynamically solve exact 0-1 knapsack site selection for any budget."""
    data = _load_artifacts()
    df = data["site_ranking"].copy()
    reg_upper = region.strip().upper()
    if reg_upper != "ALL":
        df = df.loc[df["region"] == reg_upper].reset_index(drop=True)
        if df.empty:
            raise HTTPException(status_code=404, detail=f"No sites found in region '{reg_upper}'.")

    ranked = select_sites_knapsack(df, budget=budget)
    selected = ranked.loc[ranked["selected_in_budget"]]
    reg_summary = summarize_regions_for_verification(ranked)

    return {
        "budget": budget,
        "region_filter": reg_upper,
        "max_possible_cost": int(ranked["audit_cost"].sum()),
        "selected_sites_count": int(len(selected)),
        "selected_total_cost": int(selected["audit_cost"].sum()),
        "selected_total_value": round(float(selected["total_verification_value"].sum()), 4),
        "selected_ghost_candidates": int(selected["ghost_candidate_species_count"].sum()),
        "selected_possible_losses": int(selected["possible_loss_species_count"].sum()),
        "region_summary": reg_summary.to_dict(orient="records"),
        "sites": ranked.to_dict(orient="records"),
    }


@app.get("/api/trajectories")
def trajectories(
    region: str = Query(default="ALL"),
    status: str = Query(default="ALL"),
    species_id: str = Query(default="ALL"),
    limit: int = Query(default=150, ge=1, le=1200),
) -> dict[str, Any]:
    data = _load_artifacts()
    df = data["trajectories"].copy()
    if region.upper() != "ALL":
        df = df.loc[df["region"] == region.upper()]
    if status != "ALL":
        df = df.loc[df["ecological_status"] == status]
    if species_id.upper() != "ALL":
        df = df.loc[df["species_id"] == species_id.upper()]

    df = df.sort_values(
        ["ghost_population_score", "posterior_uncertainty_w3"], ascending=[False, False]
    )
    return {
        "total_matching": int(len(df)),
        "items": df.head(limit).to_dict(orient="records"),
    }


def _frontend_response(frontend_path: str = "") -> FileResponse:
    if not FRONTEND_DIST_DIR.is_dir():
        raise HTTPException(status_code=404, detail="Frontend build is not available.")

    frontend_root = FRONTEND_DIST_DIR.resolve()
    requested_file = (frontend_root / frontend_path).resolve()
    try:
        requested_file.relative_to(frontend_root)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail="Not found.") from exc

    if requested_file.is_file():
        return FileResponse(requested_file)

    index_file = frontend_root / "index.html"
    if not index_file.is_file():
        raise HTTPException(status_code=404, detail="Frontend entry point is not available.")
    return FileResponse(index_file)


@app.get("/", include_in_schema=False)
def frontend_index() -> FileResponse:
    return _frontend_response()


@app.get("/{frontend_path:path}", include_in_schema=False)
def frontend_route(frontend_path: str) -> FileResponse:
    if frontend_path == "api" or frontend_path.startswith("api/"):
        raise HTTPException(status_code=404, detail="Not found.")
    return _frontend_response(frontend_path)
