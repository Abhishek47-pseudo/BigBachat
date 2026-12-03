import React, { useMemo, useState } from 'react';
import { View, Text, TouchableOpacity, StyleSheet, Modal, useWindowDimensions } from 'react-native';
import Svg, { Rect, Path, Circle, Line } from 'react-native-svg';
import { Ionicons } from '@expo/vector-icons';
import { useTheme } from '../theme/ThemeContext';

const RANGES = ['Day', 'Week', 'Month'];
const MODES = ['line', 'bar', 'pie'];

export default function InteractiveEnergyChart({
  title = 'Consumption Explorer',
  points = [],
  appliances = null,
  onExplain,
}) {
  const { theme } = useTheme();
  const { width: winWidth } = useWindowDimensions();
  const [range, setRange] = useState('Day');
  const [chartMode, setChartMode] = useState('bar');
  const [showBaseline, setShowBaseline] = useState(true);
  const [selectedIdx, setSelectedIdx] = useState(null);
  const [expanded, setExpanded] = useState(false);

  const series = useMemo(() => {
    const raw = (points || []).map((p, idx) => ({
      label: p.time || p.label || `T${idx + 1}`,
      value: Number(p.kwh ?? p.actual ?? p.value ?? 0),
      baseline: Number(p.expected ?? p.forecast ?? (Number(p.kwh ?? p.value ?? 0) * 0.92)),
    }));
    if (range === 'Day') return raw.slice(-12);
    if (range === 'Week') return raw.slice(-7);
    return raw.slice(-10);
  }, [points, range]);

  const pieSlices = useMemo(() => {
    const items = appliances && appliances.length > 0
      ? appliances.map((a, i) => ({
          label: a.name || a.appliance || `Load ${i + 1}`,
          value: Number(a.share_pct ?? a.kwh ?? 20),
          color: [theme.primary, theme.accent, theme.warning, theme.success, '#8B5CF6'][i % 5],
        }))
      : [
          { label: 'Cooling (AC)', value: 42, color: theme.primary },
          { label: 'Water Heating', value: 22, color: theme.accent },
          { label: 'Refrigeration', value: 18, color: theme.warning },
          { label: 'Standby & Other', value: 18, color: theme.success },
        ];
    const total = items.reduce((s, x) => s + x.value, 0) || 1;
    return items.map(x => ({ ...x, pct: Math.round((x.value / total) * 100) }));
  }, [appliances, theme]);

  const renderChartBody = (isFull = false) => {
    const chartW = isFull ? Math.min(winWidth - 64, 640) : Math.min(winWidth - 72, 420);
    const chartH = isFull ? 220 : 150;
    const maxVal = Math.max(1, ...series.map(s => Math.max(s.value, s.baseline)));
    const selected = selectedIdx !== null ? series[selectedIdx] : null;

    if (chartMode === 'pie') {
      const size = isFull ? 180 : 140;
      const r = size / 2 - 14;
      const circ = 2 * Math.PI * r;
      let offset = 0;

      return (
        <View style={styles.pieWrap}>
          <Svg width={size} height={size}>
            {pieSlices.map((sl, i) => {
              const dash = (sl.pct / 100) * circ;
              const el = (
                <Circle
                  key={sl.label}
                  cx={size / 2}
                  cy={size / 2}
                  r={r}
                  fill="transparent"
                  stroke={sl.color}
                  strokeWidth={22}
                  strokeDasharray={`${dash} ${circ - dash}`}
                  strokeDashoffset={-offset}
                  onPress={() => setSelectedIdx(i)}
                />
              );
              offset += dash;
              return el;
            })}
          </Svg>
          <View style={styles.pieLegend}>
            {pieSlices.map((sl, i) => (
              <TouchableOpacity
                key={sl.label}
                onPress={() => setSelectedIdx(i)}
                style={styles.legendItem}
              >
                <View style={[styles.dot, { backgroundColor: sl.color }]} />
                <Text style={{ color: selectedIdx === i ? theme.primary : theme.textSecondary, fontSize: 12, fontWeight: '600' }}>
                  {sl.label}: {sl.pct}%
                </Text>
              </TouchableOpacity>
            ))}
          </View>
        </View>
      );
    }

    if (series.length === 0) {
      return (
        <View style={[styles.emptyBox, { height: chartH }]}>
          <Text style={{ color: theme.textMuted, fontSize: 12 }}>No telemetry points available for this period.</Text>
        </View>
      );
    }

    const barGap = 6;
    const stepW = chartW / Math.max(1, series.length);
    const barW = Math.max(8, stepW - barGap);

    const linePath = series
      .map((pt, i) => {
        const x = i * stepW + stepW / 2;
        const y = chartH - 16 - (pt.value / maxVal) * (chartH - 30);
        return `${i === 0 ? 'M' : 'L'} ${x.toFixed(1)} ${y.toFixed(1)}`;
      })
      .join(' ');

    const basePath = series
      .map((pt, i) => {
        const x = i * stepW + stepW / 2;
        const y = chartH - 16 - (pt.baseline / maxVal) * (chartH - 30);
        return `${i === 0 ? 'M' : 'L'} ${x.toFixed(1)} ${y.toFixed(1)}`;
      })
      .join(' ');

    return (
      <View>
        {selected && (
          <View style={[styles.tooltip, { backgroundColor: theme.cardBgElevated, borderColor: theme.primaryBorder }]}>
            <Text style={{ color: theme.textPrimary, fontSize: 12, fontWeight: '700' }}>
              {selected.label}: {selected.value.toFixed(2)} kWh
            </Text>
            {showBaseline && (
              <Text style={{ color: theme.textSecondary, fontSize: 11 }}>
                Baseline: {selected.baseline.toFixed(2)} kWh
              </Text>
            )}
          </View>
        )}

        <Svg width={chartW} height={chartH} accessibilityLabel={`${title} ${chartMode} chart`}>
          <Line x1={0} y1={chartH - 16} x2={chartW} y2={chartH - 16} stroke={theme.chartGrid} strokeWidth={1} />
          {chartMode === 'bar' ? (
            series.map((pt, i) => {
              const h = Math.max(4, (pt.value / maxVal) * (chartH - 30));
              const x = i * stepW + barGap / 2;
              const y = chartH - 16 - h;
              const isSel = selectedIdx === i;
              return (
                <Rect
                  key={`${pt.label}-${i}`}
                  x={x}
                  y={y}
                  width={barW}
                  height={h}
                  rx={4}
                  fill={isSel ? theme.accent : theme.primary}
                  onPress={() => setSelectedIdx(i)}
                />
              );
            })
          ) : (
            <>
              {showBaseline && (
                <Path d={basePath} fill="none" stroke={theme.textMuted} strokeWidth={2} strokeDasharray="4 4" />
              )}
              <Path d={linePath} fill="none" stroke={theme.accent} strokeWidth={2.5} />
              {series.map((pt, i) => {
                const x = i * stepW + stepW / 2;
                const y = chartH - 16 - (pt.value / maxVal) * (chartH - 30);
                return (
                  <Circle
                    key={`${pt.label}-${i}`}
                    cx={x}
                    cy={y}
                    r={selectedIdx === i ? 6 : 4}
                    fill={selectedIdx === i ? theme.primary : theme.accent}
                    onPress={() => setSelectedIdx(i)}
                  />
                );
              })}
            </>
          )}
        </Svg>
        <Text style={{ color: theme.textMuted, fontSize: 11, marginTop: 4 }}>
          Tap any bar or point to inspect values.
        </Text>
      </View>
    );
  };

  return (
    <View style={[styles.card, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
      <View style={styles.topRow}>
        <Text style={[styles.title, { color: theme.textPrimary }]}>{title}</Text>
        <View style={styles.iconActions}>
          {onExplain && (
            <TouchableOpacity onPress={onExplain} style={styles.iconBtn} accessibilityLabel="Explain this chart">
              <Ionicons name="help-circle-outline" size={18} color={theme.accent} />
            </TouchableOpacity>
          )}
          <TouchableOpacity onPress={() => setExpanded(true)} style={styles.iconBtn} accessibilityLabel="Expand chart">
            <Ionicons name="expand-outline" size={18} color={theme.textSecondary} />
          </TouchableOpacity>
        </View>
      </View>

      <View style={styles.controlsRow}>
        <View style={styles.pillGroup}>
          {RANGES.map(r => (
            <TouchableOpacity
              key={r}
              onPress={() => { setRange(r); setSelectedIdx(null); }}
              style={[styles.pill, { backgroundColor: range === r ? theme.primaryLight : theme.inputBg }]}
            >
              <Text style={{ color: range === r ? theme.primary : theme.textSecondary, fontSize: 11, fontWeight: '700' }}>{r}</Text>
            </TouchableOpacity>
          ))}
        </View>

        <View style={styles.pillGroup}>
          {MODES.map(m => (
            <TouchableOpacity
              key={m}
              onPress={() => { setChartMode(m); setSelectedIdx(null); }}
              style={[styles.pill, { backgroundColor: chartMode === m ? theme.accentSoft : theme.inputBg }]}
            >
              <Text style={{ color: chartMode === m ? theme.accent : theme.textSecondary, fontSize: 11, fontWeight: '700', textTransform: 'capitalize' }}>
                {m}
              </Text>
            </TouchableOpacity>
          ))}
        </View>
      </View>

      {chartMode !== 'pie' && (
        <TouchableOpacity onPress={() => setShowBaseline(v => !v)} style={styles.legendToggle}>
          <View style={[styles.dot, { backgroundColor: showBaseline ? theme.textMuted : theme.cardBorder }]} />
          <Text style={{ color: theme.textSecondary, fontSize: 11 }}>
            {showBaseline ? 'Showing Historical Baseline (Tap to hide)' : 'Baseline Hidden (Tap to show)'}
          </Text>
        </TouchableOpacity>
      )}

      {renderChartBody(false)}

      <Modal visible={expanded} transparent animationType="slide" onRequestClose={() => setExpanded(false)}>
        <View style={[styles.modalBg, { backgroundColor: theme.modalOverlay }]}>
          <View style={[styles.modalCard, { backgroundColor: theme.cardBgElevated, borderColor: theme.cardBorder }]}>
            <View style={styles.topRow}>
              <Text style={[styles.title, { color: theme.textPrimary }]}>{title} ({range})</Text>
              <TouchableOpacity onPress={() => setExpanded(false)}>
                <Ionicons name="close" size={22} color={theme.textPrimary} />
              </TouchableOpacity>
            </View>
            {renderChartBody(true)}
          </View>
        </View>
      </Modal>
    </View>
  );
}

const styles = StyleSheet.create({
  card: { borderRadius: 14, borderWidth: 1, padding: 14, marginBottom: 14 },
  topRow: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 },
  title: { fontSize: 15, fontWeight: '700' },
  iconActions: { flexDirection: 'row', gap: 8 },
  iconBtn: { padding: 4 },
  controlsRow: { flexDirection: 'row', justifyContent: 'space-between', marginBottom: 10, flexWrap: 'wrap', gap: 6 },
  pillGroup: { flexDirection: 'row', gap: 4 },
  pill: { paddingHorizontal: 9, paddingVertical: 5, borderRadius: 8 },
  legendToggle: { flexDirection: 'row', alignItems: 'center', gap: 6, marginBottom: 8 },
  dot: { width: 8, height: 8, borderRadius: 4 },
  tooltip: { padding: 8, borderRadius: 8, borderWidth: 1, marginBottom: 8 },
  emptyBox: { justifyContent: 'center', alignItems: 'center' },
  pieWrap: { flexDirection: 'row', alignItems: 'center', gap: 14 },
  pieLegend: { flex: 1, gap: 6 },
  legendItem: { flexDirection: 'row', alignItems: 'center', gap: 6 },
  modalBg: { flex: 1, justifyContent: 'center', padding: 16 },
  modalCard: { borderRadius: 16, borderWidth: 1, padding: 18, maxWidth: 680, width: '100%', alignSelf: 'center' },
});
