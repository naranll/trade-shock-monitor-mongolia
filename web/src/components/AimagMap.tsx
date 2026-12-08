/** Centre panel: one polygon per unit, filled by the latest month-on-month price change. Click to select. */
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { EChart, echarts, type ChartClick } from './EChart';
import { MapCard } from './MapCard';
import { CardLink } from './CardLink';
import { color, mix, type as font } from '../theme/tokens';
import {
  CAPITAL_ID,
  LABEL_NUDGE,
  MAP_ASPECT_SCALE,
  MAP_DIMMED,
  MAP_FULL_LABELS_MIN_WIDTH,
  MAP_HIT_SIZE,
  MAP_MARGIN,
  MAP_ZOOM,
  MAP_ZOOM_PULL,
  OUTSIDE_LABELS,
} from '../theme/layout';
import { ARROW, DIRECTION_WORD, direction, percentChange, price } from '../data/format';
import type { MapFile, Series } from '../data/types';

const MAP_NAME = 'mn-adm1';
/** the faintest fill of a real change, so that a small rise still differs from "unchanged" */
const MIN_STRENGTH = 0.45;

function fill(change: number, largest: number): string {
  const way = direction(change);
  if (way === 'unchanged') return color.mapUnchanged;
  const strength = MIN_STRENGTH + (1 - MIN_STRENGTH) * (Math.abs(change) / largest);
  return mix(color.mapUnchanged, way === 'rise' ? color.mapRise : color.mapFall, strength);
}

const valueText = (change: number) => `${ARROW[direction(change)]} ${percentChange(change)}`;

function tooltip(unit: Series, priceUnit: string): HTMLElement {
  const box = document.createElement('div');
  const lines = [
    unit.name_en,
    `${valueText(unit.summary.change_1m_pct)} in ${unit.summary.last_month}`,
    `${price(unit.summary.latest_price_mnt)} ${priceUnit}`,
  ];
  if (unit.summary.change_1m_pct === 0) lines.push('Unchanged price; may be carried forward');
  lines.forEach((text, i) => {
    const line = box.appendChild(document.createElement(i === 0 ? 'strong' : 'div'));
    line.textContent = text;
  });
  return box;
}

interface Props {
  map: MapFile;
  units: Series[];
  month: string;
  priceUnit: string;
  goodName: string;
  selectedId: string | null;
  onSelect: (id: string | null) => void;
}

export function AimagMap({ map, units, month, priceUnit, goodName, selectedId, onSelect }: Props) {
  const panel = useRef<HTMLElement>(null);
  const [registered, setRegistered] = useState(false);
  useEffect(() => {
    echarts.registerMap(MAP_NAME, map as never);
    setRegistered(true);
  }, [map]);

  /** Middle of the whole country, [longitude, latitude]. */
  const middle = useMemo(() => {
    const points = map.features.flatMap((f) => f.geometry.coordinates.flatMap((part) => part[0]));
    return [0, 1].map((axis) => {
      const values = points.map((p) => p[axis]);
      return (Math.min(...values) + Math.max(...values)) / 2;
    });
  }, [map]);

  const changes = units.map((u) => u.summary.change_1m_pct);
  const largest = Math.max(...changes.map(Math.abs), Number.EPSILON);
  const selected = units.find((u) => u.id === selectedId) ?? null;
  const selectedFeature = map.features.find((f) => f.properties.name === selectedId) ?? null;

  const option = useCallback(
    (width: number) => {
      const byId = new Map(units.map((u) => [u.id, u]));
      const fullLabels = width >= MAP_FULL_LABELS_MIN_WIDTH;
      const textStyle = {
        fontFamily: font.family,
        fontSize: font.small,
        lineHeight: 15,
        textBorderColor: color.page,
        textBorderWidth: 3,
      };
      const labels: object[] = [];
      const pins: object[] = [];
      const targets: object[] = [];
      const leaders: object[] = [];
      for (const feature of map.features) {
        const { name: id, name_en: name, label_point: inside } = feature.properties;
        const unit = byId.get(id)!;
        const capital = id === CAPITAL_ID;
        const outside = OUTSIDE_LABELS[id];
        const chosen = id === selectedId;
        const dimmed = selectedId !== null && !chosen;
        const value = valueText(unit.summary.change_1m_pct);
        const text =
          fullLabels || capital || chosen ? `${name}\n${value}` : ARROW[direction(unit.summary.change_1m_pct)];
        const show = fullLabels || capital || chosen || !outside;
        if (outside && show) leaders.push({ coords: [inside, outside.leader] });
        // a pin without a label would be a mystery dot, so pins follow their labels
        if (show && (outside || capital)) {
          pins.push({ value: inside, symbolSize: capital ? 11 : 8, unit });
          targets.push({ value: inside, unit });
        }
        if (show) {
          labels.push({
            value: outside?.label ?? LABEL_NUDGE[id] ?? inside,
            unit,
            label: {
              formatter: text,
              fontWeight: capital || chosen ? 'bold' : 'normal',
              color: dimmed ? color.textMuted : color.textPrimary,
            },
          });
        }
      }
      const chosenPoint = selectedFeature?.properties.label_point;
      return {
        tooltip: {
          trigger: 'item',
          backgroundColor: color.raised,
          borderColor: color.borderStrong,
          textStyle: { color: color.textPrimary, fontFamily: font.family, fontSize: font.body },
          formatter: (p: { name: string; data?: { unit?: Series } }) => {
            const unit = p.data?.unit ?? byId.get(p.name);
            // the selected unit already has its card
            return unit && unit.id !== selectedId ? tooltip(unit, priceUnit) : '';
          },
        },
        geo: {
          map: MAP_NAME,
          aspectScale: MAP_ASPECT_SCALE,
          left: MAP_MARGIN,
          right: MAP_MARGIN,
          top: MAP_MARGIN,
          bottom: MAP_MARGIN,
          zoom: chosenPoint ? MAP_ZOOM : 1,
          center: chosenPoint ? middle.map((m, i) => m + (chosenPoint[i] - m) * MAP_ZOOM_PULL) : undefined,
          roam: false,
          selectedMode: false,
          itemStyle: { areaColor: color.mapUnchanged, borderColor: color.textMuted, borderWidth: 0.8 },
          emphasis: { label: { show: false } },
          label: { show: false },
          // hover only thickens the border: the fill keeps saying rise, fall or unchanged
          regions: units.map((u) => {
            const areaColor = fill(u.summary.change_1m_pct, largest);
            const opacity = selectedId !== null && u.id !== selectedId ? MAP_DIMMED : 1;
            return {
              name: u.id,
              itemStyle: { areaColor, opacity },
              emphasis: { itemStyle: { areaColor, opacity: 1, borderColor: color.textPrimary, borderWidth: 2 } },
            };
          }),
        },
        series: [
          {
            type: 'lines',
            coordinateSystem: 'geo',
            data: leaders,
            silent: true,
            lineStyle: { color: color.textSecondary, width: 1, opacity: 1 },
            z: 3,
          },
          {
            // outline of the selected unit, drawn over its neighbours: the only glow on the page
            type: 'lines',
            coordinateSystem: 'geo',
            polyline: true,
            silent: true,
            data: selectedFeature?.geometry.coordinates.map((part) => ({ coords: part[0] })) ?? [],
            lineStyle: {
              color: color.textPrimary,
              width: 2.5,
              opacity: 1,
              shadowColor: color.textPrimary,
              shadowBlur: 10,
            },
            z: 3,
          },
          {
            type: 'scatter',
            coordinateSystem: 'geo',
            data: pins,
            symbol: 'circle',
            itemStyle: { color: color.textPrimary, borderColor: color.page, borderWidth: 2, opacity: 1 },
            z: 4,
          },
          {
            type: 'scatter',
            coordinateSystem: 'geo',
            data: labels,
            symbolSize: 1,
            itemStyle: { color: 'transparent' },
            label: { show: true, position: 'inside', ...textStyle },
            cursor: 'pointer',
            z: 5,
          },
          {
            // invisible, larger click targets over the small units, Ulaanbaatar first of all
            type: 'scatter',
            coordinateSystem: 'geo',
            data: targets,
            symbol: 'circle',
            symbolSize: MAP_HIT_SIZE,
            itemStyle: { color: 'transparent' },
            emphasis: { disabled: true },
            cursor: 'pointer',
            z: 6,
          },
        ],
      };
    },
    [map, units, largest, priceUnit, selectedId, selectedFeature, middle],
  );

  const onClick = useCallback(
    (hit: ChartClick | null) => {
      if (!hit) return onSelect(null);
      const id = hit.componentType === 'geo' ? hit.name : (hit.data as { unit?: Series } | undefined)?.unit?.id;
      if (id) onSelect(id);
    },
    [onSelect],
  );

  const rises = changes.filter((c) => c > 0).length;
  const falls = changes.filter((c) => c < 0).length;
  const summary =
    `Map of Mongolia, ${units.length} units. In ${month} the price rose in ${rises}, fell in ${falls} ` +
    `and was unchanged in ${changes.length - rises - falls}. Every change is in the ranked list, ` +
    `where a unit can also be selected.${selected ? ` Selected: ${selected.name_en}.` : ''}`;

  const smallest = Math.min(...changes, 0);
  const biggest = Math.max(...changes, 0);

  return (
    <section id="map-panel" className="panel area-map" aria-labelledby="map-title" ref={panel} tabIndex={-1}>
      <h2 id="map-title">
        {goodName}: price change by aimag, {month} against the month before
      </h2>
      <div className="map-stage">
        {registered && <EChart option={option} label={summary} className="map-chart" onClick={onClick} />}
        {selected && selectedFeature && (
          <MapCard
            unit={selected}
            nUnits={units.length}
            tied={units.filter((u) => u.summary.change_rank === selected.summary.change_rank).length - 1}
            priceUnit={priceUnit}
            // keep the card away from the unit it describes
            side={selectedFeature.properties.label_point[0] > middle[0] ? 'left' : 'right'}
            edge={selectedFeature.properties.label_point[1] > middle[1] ? 'bottom' : 'top'}
            onReset={() => {
              onSelect(null);
              panel.current?.focus();
            }}
          />
        )}
      </div>
      <ul className="map-key">
        <li>
          <span className="swatch" style={{ background: fill(biggest, largest) }} aria-hidden="true" />
          {ARROW.rise} {DIRECTION_WORD.rise}, {biggest > 0 ? `largest ${percentChange(biggest)}` : 'none this month'}
        </li>
        <li>
          <span className="swatch swatch-unchanged" aria-hidden="true" />
          {ARROW.unchanged} {DIRECTION_WORD.unchanged}, may be carried forward
        </li>
        <li>
          <span className="swatch" style={{ background: fill(smallest, largest) }} aria-hidden="true" />
          {ARROW.fall} {DIRECTION_WORD.fall}, {smallest < 0 ? `largest ${percentChange(smallest)}` : 'none this month'}
        </li>
        <li>Stronger fill = larger change</li>
      </ul>
      <p className="footnote">
        <CardLink card={map.card} about="map" /> · Prices: National Statistics Office of Mongolia · {map.attribution}
      </p>
    </section>
  );
}
