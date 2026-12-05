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
    heuristic_calls: int
    elapsed_ms: float
    lam: float
    duration_min: float


class RouteResponse(BaseModel):
    baseline: RoutePath
    risk_weighted: RoutePath
    risk_reduction_rate: float | None
    extra_distance_m: float
    same_route: bool
    notice: str


class PlaceResult(BaseModel):
    id: str
    name: str
    address: str
    road_address: str | None
    lon: float
    lat: float
    category: str
    in_service_area: bool


class PlaceSearchResponse(BaseModel):
    query: str
    results: list[PlaceResult]
