import React, { useState } from 'react';
import { View, Text, StyleSheet, Dimensions, TouchableOpacity } from 'react-native';
import Svg, { Path, Line, Circle, Rect, Text as SvgText } from 'react-native-svg';
import { useTheme } from '../theme/ThemeContext';

export default function ForecastChart({ points, height = 220 }) {
  const { theme, isDark } = useTheme();
  const screenWidth = Dimensions.get('window').width;
  const chartWidth = screenWidth - 48; // card padding

  // Find index of "now" marker
  const nowIndex = points.findIndex(p => p.isNow) !== -1 ? points.findIndex(p => p.isNow) : 0;
  const [selectedIndex, setSelectedIndex] = useState(nowIndex + 2); // default to upcoming forecast peak

  if (!points || points.length === 0) return null;

  // Extract min and max values including upper/lower bands
  const allValues = [];
  points.forEach(p => {
    if (p.actual !== undefined) allValues.push(p.actual);
    if (p.forecast !== undefined) allValues.push(p.forecast);
    if (p.upper !== undefined) allValues.push(p.upper);
    if (p.lower !== undefined) allValues.push(p.lower);
  });

  const minVal = Math.min(...allValues) * 0.94;
  const maxVal = Math.max(...allValues) * 1.05;

  const padLeft = 14;
  const padRight = 14;
  const plotWidth = chartWidth - padLeft - padRight;
  const plotHeight = height - 50;

  const getX = index => padLeft + (index / (points.length - 1)) * plotWidth;
  const getY = val => plotHeight - ((val - minVal) / (maxVal - minVal)) * (plotHeight - 20) + 10;

  // Paths construction
  let historyPath = '';
  let forecastPath = '';
  let upperBandPath = '';
  let lowerBandPoints = [];

  points.forEach((p, i) => {
    const x = getX(i);

    // Historical points up to 'now'
    if (i <= nowIndex) {
      const val = p.actual || p.forecast || 0;
      const y = getY(val);
      if (i === 0) {
        historyPath = `M ${x} ${y}`;
      } else {
        historyPath += ` L ${x} ${y}`;
      }
    }

    // Forecast points starting from 'now'
    if (i >= nowIndex) {
      const val = p.forecast !== undefined ? p.forecast : p.actual;
      const y = getY(val);
      if (i === nowIndex) {
        forecastPath = `M ${x} ${y}`;
      } else {
        forecastPath += ` L ${x} ${y}`;
      }

      // Confidence band points
      if (p.upper !== undefined && p.lower !== undefined) {
        const yUpper = getY(p.upper);
        const yLower = getY(p.lower);
        if (upperBandPath === '') {
          upperBandPath = `M ${x} ${yUpper}`;
        } else {
          upperBandPath += ` L ${x} ${yUpper}`;
        }
        lowerBandPoints.unshift({ x, y: yLower });
      }
    }
  });

  let bandPolygonPath = '';
  if (upperBandPath && lowerBandPoints.length > 0) {
    bandPolygonPath = upperBandPath;
    lowerBandPoints.forEach(pt => {
      bandPolygonPath += ` L ${pt.x} ${pt.y}`;
    });
    bandPolygonPath += ' Z';
  }

  const selectedPoint = points[selectedIndex] || points[points.length - 1];
  const isSelectedForecast = selectedPoint.forecast !== undefined;
  const selectedVal = isSelectedForecast ? selectedPoint.forecast : selectedPoint.actual;

  return (
    <View style={styles.container}>
      {/* Interactive Tooltip Card */}
      <View
        style={[
          styles.tooltipBar,
          {
            backgroundColor: theme.cardHover,
            borderColor: theme.cardBorder,
          },
        ]}
      >
        <View style={styles.tooltipLeft}>
          <Text style={[styles.tooltipTime, { color: theme.textSecondary }]}>
            {selectedPoint.time}
          </Text>
          <Text style={[styles.tooltipVal, { color: theme.accent }]}>
            {selectedVal?.toLocaleString()} <Text style={styles.tooltipUnit}>kWh</Text>
          </Text>
        </View>

        <View style={styles.tooltipRight}>
          {isSelectedForecast && selectedPoint.upper && selectedPoint.lower ? (
            <View style={styles.confidenceBadge}>
              <Text style={[styles.confidenceLabel, { color: theme.textMuted }]}>
                90% Confidence Band:
              </Text>
              <Text style={[styles.confidenceRange, { color: theme.textPrimary }]}>
                {selectedPoint.lower.toLocaleString()} – {selectedPoint.upper.toLocaleString()} kWh
              </Text>
            </View>
          ) : (
            <View style={styles.confidenceBadge}>
              <Text style={[styles.confidenceLabel, { color: theme.success }]}>
                Past Verified Usage
              </Text>
              <Text style={[styles.confidenceRange, { color: theme.textPrimary }]}>
                Recorded community power
              </Text>
            </View>
          )}
        </View>
      </View>

      {/* SVG Plot */}
      <View style={{ width: chartWidth, height, alignSelf: 'center' }}>
        <Svg width={chartWidth} height={height}>
          {/* Horizontal Grid lines */}
          <Line
            x1={padLeft}
            y1={plotHeight}
            x2={chartWidth - padRight}
            y2={plotHeight}
            stroke={theme.chartGrid}
            strokeWidth="1"
          />
          <Line
            x1={padLeft}
            y1={plotHeight / 2}
            x2={chartWidth - padRight}
            y2={plotHeight / 2}
            stroke={theme.chartGrid}
            strokeWidth="1"
            strokeDasharray="4 4"
          />

          {/* Confidence Band Polygon */}
          {bandPolygonPath ? (
            <Path d={bandPolygonPath} fill={theme.chartBand} />
          ) : null}

          {/* Historical Line (Solid) */}
          <Path
            d={historyPath}
            fill="none"
            stroke={theme.chartHistorical}
            strokeWidth="2.5"
            strokeLinecap="round"
          />

          {/* Forecast Line (Dashed, Accent color) */}
          <Path
            d={forecastPath}
            fill="none"
            stroke={theme.accent}
            strokeWidth="2.5"
            strokeDasharray="5 4"
            strokeLinecap="round"
          />

          {/* "NOW" Vertical Marker */}
          {nowIndex >= 0 && (
            <>
              <Line
                x1={getX(nowIndex)}
                y1={6}
                x2={getX(nowIndex)}
                y2={plotHeight}
                stroke={theme.primary}
                strokeWidth="1.5"
                strokeDasharray="3 3"
              />
              <Rect
                x={getX(nowIndex) - 18}
                y={2}
                width={36}
                height={16}
                rx={4}
                fill={theme.primary}
              />
              <SvgText
                x={getX(nowIndex)}
                y={13}
                fill="#FFFFFF"
                fontSize="9"
                fontWeight="700"
                textAnchor="middle"
              >
                NOW
              </SvgText>
            </>
          )}

          {/* Active scrubbing cursor */}
          <Line
            x1={getX(selectedIndex)}
            y1={24}
            x2={getX(selectedIndex)}
            y2={plotHeight}
            stroke={theme.accent}
            strokeWidth="1.5"
          />
          <Circle
            cx={getX(selectedIndex)}
            cy={getY(selectedVal)}
            r={5}
            fill={theme.accent}
            stroke={theme.cardBg}
            strokeWidth="2"
          />
        </Svg>

        {/* Touch zones across x-axis */}
        <View style={[StyleSheet.absoluteFill, { flexDirection: 'row' }]}>
          {points.map((_, i) => (
            <TouchableOpacity
              key={`touch-${i}`}
              style={{ flex: 1, height: '100%' }}
              onPress={() => setSelectedIndex(i)}
              activeOpacity={1}
            />
          ))}
        </View>
      </View>

      {/* Legend Row */}
      <View style={styles.legendRow}>
        <View style={styles.legendItem}>
          <View style={[styles.legendSolid, { backgroundColor: theme.chartHistorical }]} />
          <Text style={[styles.legendText, { color: theme.textSecondary }]}>Past Usage</Text>
        </View>

        <View style={styles.legendItem}>
          <View style={[styles.legendDashed, { borderColor: theme.accent }]} />
          <Text style={[styles.legendText, { color: theme.textSecondary }]}>Predicted (AI Forecast)</Text>
        </View>

        <View style={styles.legendItem}>
          <View style={[styles.legendBox, { backgroundColor: theme.chartBand }]} />
          <Text style={[styles.legendText, { color: theme.textSecondary }]}>Expected Range</Text>
        </View>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    marginVertical: 4,
  },
  tooltipBar: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: 14,
    paddingVertical: 10,
    borderRadius: 10,
    borderWidth: 1,
    marginBottom: 12,
  },
  tooltipLeft: {},
  tooltipTime: {
    fontSize: 12,
    fontWeight: '500',
  },
  tooltipVal: {
    fontSize: 20,
    fontWeight: '800',
    fontFamily: 'monospace',
    marginTop: 2,
  },
  tooltipUnit: {
    fontSize: 13,
    fontWeight: '600',
  },
  tooltipRight: {
    alignItems: 'flex-end',
  },
  confidenceBadge: {
    alignItems: 'flex-end',
  },
  confidenceLabel: {
    fontSize: 11,
    fontWeight: '500',
  },
  confidenceRange: {
    fontSize: 12,
    fontWeight: '700',
    fontFamily: 'monospace',
    marginTop: 2,
  },
  legendRow: {
    flexDirection: 'row',
    justifyContent: 'center',
    alignItems: 'center',
    gap: 16,
    marginTop: 6,
  },
  legendItem: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  legendSolid: {
    width: 14,
    height: 3,
    borderRadius: 1,
  },
  legendDashed: {
    width: 14,
    height: 0,
    borderTopWidth: 2,
    borderStyle: 'dashed',
  },
  legendBox: {
    width: 12,
    height: 10,
    borderRadius: 2,
  },
  legendText: {
    fontSize: 11,
    fontWeight: '500',
  },
});
