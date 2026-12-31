import React, { useEffect, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import "leaflet.markercluster";
import "leaflet.markercluster/dist/MarkerCluster.css";
import "leaflet.markercluster/dist/MarkerCluster.Default.css";
import { HeatLayer } from "leaflet.heat";
import { MapContainer, GeoJSON, Circle, useMap, useMapEvents } from "react-leaflet";
import india from "./india.json";
import karnatakaDistricts from "./karnataka_districts.json";

function Points({ points, mode }) {
  const map = useMap();
  useEffect(() => {
    let g =
      mode === "Markers"
        ? L.markerClusterGroup({
            maxClusterRadius: 34,
            iconCreateFunction: (c) =>
              L.divIcon({
                html: String(
                  c
                    .getAllChildMarkers()
                    .reduce((n, x) => n + Number(x.options.title), 0),
                ),
                className: "pin",
                iconSize: [34, 34],
              }),
          })
        : L.layerGroup();
    const coords = points.map((p) => [p.lat, p.lon]);
    if (points.length)
      map.fitBounds(coords, {
        padding: [35, 35],
        maxZoom: 10,
        animate: !matchMedia("(prefers-reduced-motion: reduce)").matches,
      });
    if (mode === "Heat")
      g.addLayer(
        new HeatLayer(
          points.map((p) => [p.lat, p.lon, p.count]),
          {
            radius: 29,
            max: Math.max(...points.map((p) => p.count), 1),
            maxZoom: 8,
          },
        ) as unknown as L.Layer,
      );
    else
      points.forEach((p, i) => {
        const c =
          p.cluster < 0
            ? "#8a99a9"
            : "hsl(" + 170 + p.cluster * 67 + ",80%,48%)";
        const m =
          mode === "Markers"
            ? L.marker(coords[i], {
                title: String(p.count),
                icon: L.divIcon({
                  html: String(p.count),
                  className: "pin",
                  iconSize: [30, 30],
                }),
              })
            : L.circleMarker(coords[i], {
                radius: 4 + Math.sqrt(p.count),
                color: c,
                weight: 1,
                fillOpacity: 0.66,
              });
        m.bindTooltip(
          p.count +
            " records · " +
            (p.cluster < 0 ? "Noise" : "Cluster " + (p.cluster + 1)),
        ).addTo(g);
      });
    g.addTo(map);
    return () => {
      map.removeLayer(g);
    };
  }, [points, mode, map]);
  return null;
}

function MapClick({ active, onPick }: { active: boolean; onPick: (lat: number, lon: number) => void }) {
  useMapEvents({
    click(e) {
      if (active) onPick(Number(e.latlng.lat.toFixed(3)), Number(e.latlng.lng.toFixed(3)));
    },
  });
  return null;
}

const CHOROPLETH_SCALE = ["#1e3a5f", "#2563eb", "#0ea5e9", "#10b981", "#f59e0b", "#ef4444"];

function colorForCount(count: number, maxCount: number) {
  if (!count || maxCount <= 0) return "#1e293b";
  const ratio = count / maxCount;
  const idx = Math.min(
    CHOROPLETH_SCALE.length - 1,
    Math.floor(ratio * (CHOROPLETH_SCALE.length - 1)) + 1,
  );
  return CHOROPLETH_SCALE[idx];
}

export default function Geo({ api, q, E, s, source, onSelectDistrict }: any) {
  const isAggregate = source?.data_mode === "aggregate";
  const isSynthetic = source?.data_mode === "synthetic";
  const [mode, M] = useState(isAggregate ? "Choropleth" : "Clusters"),
    [algo, setAlgo] = useState<"dbscan" | "hdbscan" | "kmeans">("dbscan"),
    [params, K] = useState(""),
    [d, D] = useState<any>(),
    [mlClust, setMlClust] = useState<any>(),
    [choro, C] = useState<any>(),
    [radCenter, setRadCenter] = useState<{ lat: number; lon: number }>({ lat: 12.97, lon: 77.59 }),
    [radKm, setRadKm] = useState(20),
    [radResult, setRadResult] = useState<any>(),
    [stationName, setStationName] = useState(""),
    [stationData, setStationData] = useState<any>();

  useEffect(() => {
    M(isAggregate ? "Choropleth" : "Clusters");
  }, [isAggregate]);

  useEffect(() => {
    let alive = true;
    api("geo/choropleth?" + q)
      .then((x) => alive && C(x))
      .catch((x) => alive && E(x.message));
    if (!isAggregate) {
      api("geo/hotspots?" + q + params)
        .then((x) => alive && D(x))
        .catch((x) => alive && E(x.message));
      api("ml/clustering?" + q + params)
        .then((x) => alive && setMlClust(x))
        .catch(() => {});
    } else {
      D(null);
      setMlClust(null);
    }
    return () => {
      alive = false;
    };
  }, [params, q, isAggregate]);

  const runRadius = async (lat = radCenter.lat, lon = radCenter.lon, km = radKm) => {
    try {
      const res = await api(`geo/radius?${q}&lat=${lat}&lon=${lon}&radius_km=${km}`);
      setRadResult(res);
    } catch (err: any) {
      E(err.message);
    }
  };

  const runStation = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!stationName.trim()) return;
    try {
      const res = await api(`geo/by-station/${encodeURIComponent(stationName.trim())}?${q}`);
      setStationData(res);
    } catch (err: any) {
      E(err.message);
    }
  };

  const countByGeoDistrict: Record<string, number> = {};
  (choro?.districts || []).forEach((item: any) => {
    countByGeoDistrict[item.geo_district] =
      (countByGeoDistrict[item.geo_district] || 0) + item.count;
  });
  const maxCount = Math.max(0, ...Object.values(countByGeoDistrict));
  const modes = isAggregate
    ? ["Choropleth", "Station"]
    : ["Choropleth", "Clusters", "Heat", "Markers", "Radius", "Station"];

  const activeAlgoData = mlClust?.algorithms?.[algo];
  const displayPoints =
    mode === "Clusters" && activeAlgoData?.points ? activeAlgoData.points : d?.points || [];

  return (
    <article>
      <form
        className="filters"
        onSubmit={(e) => {
          e.preventDefault();
          K("&" + new URLSearchParams(new FormData(e.currentTarget) as any));
        }}
      >
        {modes.map((x) => (
          <button
            className={mode === x ? "primary" : ""}
            type="button"
            key={x}
            onClick={() => M(x)}
          >
            {x}
          </button>
        ))}
        {!isAggregate && ["Clusters", "Heat", "Markers"].includes(mode) && (
          <>
            {mode === "Clusters" && (
              <label>
                Algorithm
                <select value={algo} onChange={(e) => setAlgo(e.target.value as any)}>
                  <option value="dbscan">DBSCAN</option>
                  <option value="hdbscan">HDBSCAN</option>
                  <option value="kmeans">K-Means</option>
                </select>
              </label>
            )}
            <label>
              Radius · km
              <input type="number" name="km" defaultValue={16} min={1} max={100} required />
            </label>
            <label>
              Minimum records
              <input type="number" name="minimum" defaultValue={12} min={2} max={500} required />
            </label>
            <button>Apply</button>
          </>
        )}
      </form>

      {mode === "Radius" && !isAggregate && (
        <div className="filters">
          <label>
            Lat
            <input
              type="number"
              step="0.01"
              value={radCenter.lat}
              onChange={(e) => setRadCenter({ ...radCenter, lat: Number(e.target.value) })}
            />
          </label>
          <label>
            Lon
            <input
              type="number"
              step="0.01"
              value={radCenter.lon}
              onChange={(e) => setRadCenter({ ...radCenter, lon: Number(e.target.value) })}
            />
          </label>
          <label>
            Radius (km)
            <input
              type="number"
              min={1}
              max={200}
              value={radKm}
              onChange={(e) => setRadKm(Number(e.target.value))}
            />
          </label>
          <button type="button" className="primary" onClick={() => runRadius()}>
            Search Circle
          </button>
          <small className="opacity-75">Tip: Click anywhere on the map to set center.</small>
        </div>
      )}

      {mode === "Station" && (
        <form className="filters" onSubmit={runStation}>
          <label>
            Police Station / Unit
            <input
              placeholder="e.g. PS-101 or Bengaluru City"
              value={stationName}
              onChange={(e) => setStationName(e.target.value)}
            />
          </label>
          <button className="primary">Analyze Station</button>
        </form>
      )}

      {isSynthetic && (
        <p style={{ color: "#f7ae45", marginBottom: 8 }}>
          Synthetic Demonstration Layer — coordinates are simulated for spatial demo only.
        </p>
      )}
      {isAggregate && choro && !choro.districts?.length && (
        <p style={{ color: "#f7ae45", marginBottom: 8 }}>
          Statewide monthly dataset selected ({source?.year_range}). Switch Source to an NCRB District-level dataset (2022 or 2014) to view the Karnataka district choropleth.
        </p>
      )}

      <h3>
        {mode === "Choropleth"
          ? `${choro?.districts?.length || 0} mapped Karnataka districts · ${s.total.toLocaleString()} total`
          : mode === "Radius"
            ? radResult
              ? `${radResult.total} incidents within ${radKm} km of (${radCenter.lat}, ${radCenter.lon})`
              : "Click map or click Search Circle to inspect radius"
            : mode === "Station"
              ? stationData
                ? `${stationData.station}: ${stationData.total} records`
                : "Enter a police station identifier to analyze"
              : activeAlgoData
                ? `${algo.toUpperCase()}: ${activeAlgoData.clusters} clusters · noise ${(activeAlgoData.noise_ratio * 100).toFixed(1)}% · silhouette ${activeAlgoData.silhouette ?? "N/A"}`
                : d
                  ? `${d.clusters} historical clusters · ${d.noise} outliers · ${s.mapped} mapped`
                  : "Loading spatial data…"}
      </h3>

      <MapContainer
        maxZoom={14}
        minZoom={4}
        center={[15.0, 76.2]}
        zoom={7}
        style={{ height: 460, background: "#162940", zIndex: 0 }}
      >
        <MapClick
          active={mode === "Radius"}
          onPick={(lat, lon) => {
            setRadCenter({ lat, lon });
            runRadius(lat, lon, radKm);
          }}
        />
        <GeoJSON
          data={india as any}
          style={{ color: "#3b5875", fillColor: "#1b3147", weight: 1 }}
          attribution="Natural Earth"
        />
        {mode === "Choropleth" && (
          <GeoJSON
            key={q + (choro?.districts?.length || 0)}
            data={karnatakaDistricts as any}
            attribution={choro?.source_name || "Karnataka Districts GeoJSON"}
            style={(feat: any) => {
              const name = feat?.properties?.district || "";
              const val = countByGeoDistrict[name] || 0;
              return {
                color: "#7ca2c4",
                weight: 1.2,
                fillColor: colorForCount(val, maxCount),
                fillOpacity: val > 0 ? 0.78 : 0.35,
              };
            }}
            onEachFeature={(feat: any, layer: any) => {
              const name = feat?.properties?.district || "Unknown";
              const val = countByGeoDistrict[name] || 0;
              layer.bindTooltip(`${name}: ${val.toLocaleString()} reported`, { sticky: true });
              if (onSelectDistrict) {
                layer.on("click", () => onSelectDistrict(name));
              }
            }}
          />
        )}
        {mode === "Radius" && !isAggregate && (
          <Circle
            center={[radCenter.lat, radCenter.lon]}
            radius={radKm * 1000}
            pathOptions={{ color: "#10b9ac", fillColor: "#10b9ac", fillOpacity: 0.2 }}
          />
        )}
        {!isAggregate && ["Clusters", "Heat", "Markers"].includes(mode) && displayPoints.length > 0 && (
          <Points points={displayPoints} mode={mode} />
        )}
        {mode === "Station" && stationData?.points?.length > 0 && (
          <Points points={stationData.points} mode="Clusters" />
        )}
      </MapContainer>

      {mlClust?.algorithms && mode === "Clusters" && (
        <div className="mt-3 overflow-auto">
          <table>
            <thead>
              <tr>
                <th>Algorithm</th>
                <th>Clusters</th>
                <th>Noise Ratio</th>
                <th>Silhouette</th>
                <th>Davies-Bouldin</th>
                <th>Calinski-Harabasz</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(mlClust.algorithms).map(([kName, v]: any) => (
                <tr key={kName}>
                  <td><b>{kName.toUpperCase()}</b></td>
                  <td>{v.clusters}</td>
                  <td>{(v.noise_ratio * 100).toFixed(1)}%</td>
                  <td>{v.silhouette ?? "—"}</td>
                  <td>{v.davies_bouldin ?? "—"}</td>
                  <td>{v.calinski_harabasz ?? "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {mode === "Radius" && radResult && (
        <div className="mt-3">
          {radResult.categories?.map((c: any) => (
            <span key={c.name} style={{ marginRight: 12 }}>
              <b>{c.name}</b>: {c.value}
            </span>
          ))}
        </div>
      )}

      {mode === "Station" && stationData && (
        <div className="mt-3">
          {stationData.message && <p>{stationData.message}</p>}
          {stationData.categories?.length > 0 && (
            <div>
              <strong>Categories: </strong>
              {stationData.categories.map((c: any) => `${c.name} (${c.value})`).join(", ")}
            </div>
          )}
          {stationData.comparison?.length > 0 && (
            <div className="mt-2">
              <strong>Top Stations Comparison: </strong>
              {stationData.comparison.map((c: any) => `${c.station}: ${c.count}`).join(" · ")}
            </div>
          )}
        </div>
      )}

      {mode === "Choropleth" && (
        <div className="flex flex-wrap items-center gap-3 mt-2 text-xs">
          <span>Legend (Reported Count):</span>
          <span>0</span>
          {CHOROPLETH_SCALE.map((col, idx) => (
            <span
              key={col}
              style={{ display: "inline-block", width: 22, height: 10, background: col, borderRadius: 2 }}
              title={`Tier ${idx + 1}`}
            />
          ))}
          <span>{maxCount.toLocaleString()}</span>
          <span className="ml-auto opacity-80">
            Source: {choro?.source_name || source?.label} ({choro?.year_range || source?.year_range})
          </span>
        </div>
      )}

      <div className="mt-2">
        {s.districts.map((x: any) => (
          <span key={x.name}>
            {x.name} {x.value.toLocaleString()}　
          </span>
        ))}
      </div>
    </article>
  );
}
