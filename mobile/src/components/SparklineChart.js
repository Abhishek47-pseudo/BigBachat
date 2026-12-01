import React, { useState, useEffect } from 'react';
import { View, Text, StyleSheet, Dimensions, TouchableOpacity } from 'react-native';
import Svg, { Path, Line, Circle, Defs, LinearGradient, Stop, Rect } from 'react-native-svg';
import { useTheme } from '../theme/ThemeContext';

export default function SparklineChart({ data, height = 140, onPointSelect }) {
  const { theme, isDark } = useTheme();
  const screenWidth = Dimensions.get('window').width;
  const chartWidth = screenWidth - 64; // accounting for padding inside card

  const getNowIndex = (arr) => {
    if (!arr || arr.length === 0) return 0;
    const explicitIdx = arr.findIndex(d => d.isNow);
    if (explicitIdx >= 0) return explicitIdx;
    const curHour = new Date().getHours();
    const curHourStr = `${String(curHour).padStart(2, '0')}:00`;
    const hourMatch = arr.findIndex(d => (d.hour || d.time) === curHourStr);
    if (hourMatch >= 0) return hourMatch;
    let closestIdx = 0;
    let minDiff = 24;
    arr.forEach((d, i) => {
      const hStr = d.hour || d.time;
      if (hStr && typeof hStr === 'string' && hStr.includes(':')) {
        const hVal = parseInt(hStr.split(':')[0], 10);
        if (!isNaN(hVal)) {
          const diff = Math.min(Math.abs(hVal - curHour), 24 - Math.abs(hVal - curHour));
          if (diff < minDiff) {
            minDiff = diff;
            closestIdx = i;
          }
        }
      }
    });
    return closestIdx;
  };

  const [selectedIndex, setSelectedIndex] = useState(() => (data ? getNowIndex(data) : 0));

  useEffect(() => {
    if (data && data.length > 0) {
      setSelectedIndex(getNowIndex(data));
    }
  }, [data]);

  if (!data || data.length === 0) return null;

  const nowIndex = getNowIndex(data);
  const activeIndex = selectedIndex >= 0 && selectedIndex < data.length ? selectedIndex : nowIndex;
  const selectedPoint = data[activeIndex] || data[0];
  const isSelectedNow = selectedPoint.isNow || activeIndex === nowIndex;

  // Min and Max calculation for scaling
  const allValues = data.flatMap(d => [d.actual, d.expected]);
  const minVal = Math.min(...allValues) * 0.95;
  const maxVal = Math.max(...allValues) * 1.05;

  const getX = index => (index / (data.length - 1)) * (chartWidth - 20) + 10;
  const getY = val => height - 30 - ((val - minVal) / (maxVal - minVal)) * (height - 50);

  // Build SVG Paths
  let actualPath = '';
  let expectedPath = '';
  let actualAreaPath = '';

  data.forEach((d, i) => {
    const x = getX(i);
    const yActual = getY(d.actual);
    const yExpected = getY(d.expected);

    if (i === 0) {
      actualPath = `M ${x} ${yActual}`;
      expectedPath = `M ${x} ${yExpected}`;
      actualAreaPath = `M ${x} ${yActual}`;
    } else {
      actualPath += ` L ${x} ${yActual}`;
      expectedPath += ` L ${x} ${yExpected}`;
      actualAreaPath += ` L ${x} ${yActual}`;
    }
  });

  const lastX = getX(data.length - 1);
  const firstX = getX(0);
  actualAreaPath += ` L ${lastX} ${height - 20} L ${firstX} ${height - 20} Z`;

  return (
    <View style={styles.container}>
      {/* Sparkline Tooltip Header */}
      <View style={styles.tooltipHeader}>
        <View style={styles.timeTag}>
          <Text style={[styles.timeLabel, { color: theme.textSecondary }]}>Time: </Text>
          <Text style={[styles.timeValue, { color: isSelectedNow ? theme.primary : theme.textPrimary }]}>
            {selectedPoint.hour || selectedPoint.time}
            {isSelectedNow ? ' (Now)' : ''}
          </Text>
        </View>

        <View style={styles.metricsCompare}>
          <View style={styles.inlineMetric}>
            <View style={[styles.legendDot, { backgroundColor: theme.primary }]} />
            <Text style={[styles.inlineLabel, { color: theme.textSecondary }]}>Used: </Text>
            <Text style={[styles.inlineValue, { color: theme.textPrimary }]}>
              {selectedPoint.actual.toLocaleString()} kWh
            </Text>
          </View>
          <View style={styles.inlineMetric}>
            <View style={[styles.legendDot, { backgroundColor: theme.textMuted }]}>
            </View>
            <Text style={[styles.inlineLabel, { color: theme.textSecondary }]}>Eco-Goal: </Text>
            <Text style={[styles.inlineValue, { color: theme.textSecondary }]}>
              {selectedPoint.expected.toLocaleString()} kWh
            </Text>
          </View>
        </View>
      </View>

      {/* SVG Canvas */}
      <View style={{ width: chartWidth, height, alignSelf: 'center' }}>
        <Svg width={chartWidth} height={height}>
          <Defs>
            <LinearGradient id="actualGradient" x1="0" y1="0" x2="0" y2="1">
              <Stop offset="0%" stopColor={theme.primary} stopOpacity={isDark ? "0.35" : "0.2"} />
              <Stop offset="100%" stopColor={theme.primary} stopOpacity="0.0" />
            </LinearGradient>
          </Defs>

          {/* Grid lines */}
          <Line
            x1="0"
            y1={height - 25}
            x2={chartWidth}
            y2={height - 25}
            stroke={theme.chartGrid}
            strokeWidth="1"
          />
          <Line
            x1="0"
            y1={height / 2}
            x2={chartWidth}
            y2={height / 2}
            stroke={theme.chartGrid}
            strokeWidth="1"
            strokeDasharray="4 4"
          />

          {/* Area Fill for Actual */}
          <Path d={actualAreaPath} fill="url(#actualGradient)" />

          {/* Expected Baseline (dashed) */}
          <Path
            d={expectedPath}
            fill="none"
            stroke={theme.textMuted}
            strokeWidth="1.8"
            strokeDasharray="4 4"
          />

          {/* Actual Demand Line */}
          <Path
            d={actualPath}
            fill="none"
            stroke={theme.primary}
            strokeWidth="2.5"
            strokeLinecap="round"
          />

          {/* NOW Vertical Reference Marker line (when user is scrubbing another point) */}
          {nowIndex >= 0 && nowIndex !== activeIndex && (
            <Line
              x1={getX(nowIndex)}
              y1={10}
              x2={getX(nowIndex)}
              y2={height - 25}
              stroke={theme.primary}
              strokeWidth="1.2"
              strokeDasharray="3 3"
              opacity={0.6}
            />
          )}

          {/* Interactive marker line */}
          <Line
            x1={getX(activeIndex)}
            y1={10}
            x2={getX(activeIndex)}
            y2={height - 25}
            stroke={theme.accent}
            strokeWidth="1.5"
            strokeDasharray="2 2"
          />

          {/* Interactive and Anomaly Circles */}
          {data.map((d, i) => {
            const isSelected = i === activeIndex;
            const isNowPoint = i === nowIndex;
            const x = getX(i);
            const y = getY(d.actual);

            return (
              <React.Fragment key={`point-${i}`}>
                {d.isAnomaly && (
                  <Circle
                    cx={x}
                    cy={y}
                    r={6}
                    fill={theme.danger}
                    stroke={theme.cardBg}
                    strokeWidth="2"
                  />
                )}
                {isNowPoint && !isSelected && (
                  <Circle
                    cx={x}
                    cy={y}
                    r={4}
                    fill={theme.primary}
                    stroke={theme.cardBg}
                    strokeWidth="1.5"
                  />
                )}
                {isSelected && (
                  <Circle
                    cx={x}
                    cy={y}
                    r={5}
                    fill={theme.accent}
                    stroke={theme.cardBg}
                    strokeWidth="2"
                  />
                )}
              </React.Fragment>
            );
          })}
        </Svg>

        {/* Touch zones for scrub interaction */}
        <View style={[StyleSheet.absoluteFill, { flexDirection: 'row' }]}>
          {data.map((_, i) => (
            <TouchableOpacity
              key={`zone-${i}`}
              style={{ flex: 1, height: '100%' }}
              onPress={() => {
                setSelectedIndex(i);
                if (onPointSelect) onPointSelect(data[i]);
              }}
              activeOpacity={1}
            />
          ))}
        </View>
      </View>

      {/* Hour labels row */}
      <View style={styles.hourLabelsRow}>
        {(() => {
          let indicesToShow = [];
          if (data.length <= 5) {
            indicesToShow = data.map((_, i) => i);
          } else {
            const first = 0;
            const last = data.length - 1;
            const midLeft = Math.floor(nowIndex / 2);
            const midRight = nowIndex + Math.max(1, Math.floor((last - nowIndex) / 2));
            const set = new Set([first, midLeft, nowIndex, Math.min(last - 1, midRight), last]);
            indicesToShow = Array.from(set).sort((a, b) => a - b);
          }

          return indicesToShow.map(idx => {
            const pt = data[idx];
            if (!pt) return null;
            const isNowPoint = idx === nowIndex;
            const timeStr = pt.hour || pt.time || '';
            return (
              <Text
                key={`lbl-${idx}`}
                style={[
                  styles.hourLabel,
                  isNowPoint
                    ? { color: theme.primary, fontWeight: '700' }
                    : { color: theme.textMuted },
                ]}
              >
                {isNowPoint ? `${timeStr} (Now)` : timeStr}
              </Text>
            );
          });
        })()}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    marginVertical: 4,
  },
  tooltipHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 8,
    paddingHorizontal: 2,
  },
  timeTag: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  timeLabel: {
    fontSize: 12,
  },
  timeValue: {
    fontSize: 13,
    fontWeight: '700',
    fontFamily: 'monospace',
  },
  metricsCompare: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
  },
  inlineMetric: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
  },
  legendDot: {
    width: 6,
    height: 6,
    borderRadius: 3,
  },
  inlineLabel: {
    fontSize: 11,
  },
  inlineValue: {
    fontSize: 12,
    fontWeight: '700',
    fontFamily: 'monospace',
  },
  hourLabelsRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    marginTop: 4,
    paddingHorizontal: 4,
  },
  hourLabel: {
    fontSize: 10,
    fontFamily: 'monospace',
  },
});
