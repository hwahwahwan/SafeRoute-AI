from pydantic import BaseModel, Field


class Coordinate(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class RouteRequest(BaseModel):
    origin: Coordinate
    destination: Coordinate
    risk_lambda: float = Field(default=5.0, ge=0)


class RoutePath(BaseModel):
    coords: list[tuple[float, float]]
    length_m: float
    risk_exposure: float
    nodes_expanded: int
    elapsed_ms: float
    lam: float


class RouteResponse(BaseModel):
    baseline: RoutePath
    risk_weighted: RoutePath
    notice: str
