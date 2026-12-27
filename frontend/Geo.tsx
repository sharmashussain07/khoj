import React, { useEffect, useState } from "react";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import "leaflet.markercluster";
import "leaflet.markercluster/dist/MarkerCluster.css";
import "leaflet.markercluster/dist/MarkerCluster.Default.css";
import { HeatLayer } from "leaflet.heat";
import { MapContainer, GeoJSON, useMap } from "react-leaflet";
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
    [params, K] = useState(""),
    [d, D] = useState<any>(),
    [choro, C] = useState<any>();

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
    } else {
      D(null);
    }
    return () => {
      alive = false;
    };
  }, [params, q, isAggregate]);

  const countByGeoDistrict: Record<string, number> = {};
  (choro?.districts || []).forEach((item: any) => {
    countByGeoDistrict[item.geo_district] =
      (countByGeoDistrict[item.geo_district] || 0) + item.count;
  });
  const maxCount = Math.max(0, ...Object.values(countByGeoDistrict));
  const modes = isAggregate
    ? ["Choropleth"]
    : ["Choropleth", "Clusters", "Heat", "Markers"];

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
        {!isAggregate && mode !== "Choropleth" && (
          <>
            <label>
              Radius · km
              <input
                type="number"
                name="km"
                defaultValue={16}
                min={1}
                max={100}
                required
              />
            </label>
            <label>
              Minimum records
              <input
                type="number"
                name="minimum"
                defaultValue={12}
                min={2}
                max={500}
                required
              />
            </label>
            <button>Apply</button>
          </>
        )}
      </form>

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
              layer.bindTooltip(
                `${name}: ${val.toLocaleString()} reported`,
                { sticky: true },
              );
              if (onSelectDistrict) {
                layer.on("click", () => onSelectDistrict(name));
              }
            }}
          />
        )}
        {!isAggregate && mode !== "Choropleth" && d && (
          <Points points={d.points} mode={mode} />
        )}
      </MapContainer>

      {mode === "Choropleth" && (
        <div className="flex flex-wrap items-center gap-3 mt-2 text-xs">
          <span>Legend (Reported Count):</span>
          <span>0</span>
          {CHOROPLETH_SCALE.map((col, idx) => (
            <span
              key={col}
              style={{
                display: "inline-block",
                width: 22,
                height: 10,
                background: col,
                borderRadius: 2,
              }}
              title={`Tier ${idx + 1}`}
            />
          ))}
          <span>{maxCount.toLocaleString()}</span>
          <span className="ml-auto opacity-80">
            Source: {choro?.source_name || source?.label} ({choro?.year_range || source?.year_range})
          </span>
        </div>
      )}

      {!isAggregate && mode !== "Choropleth" && (
        <p>
          {mode === "Clusters"
            ? "Hue identifies DBSCAN groups. Grey indicates noise. Larger circles contain more records."
            : mode === "Heat"
              ? "Blue to red indicates increasing density."
              : "Numbers count records within grouped grid points."}{" "}
          Locations rounded to 0.1°. Historical only.
        </p>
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
