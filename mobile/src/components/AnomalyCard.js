import React from 'react';
import { View, Text, StyleSheet, TouchableOpacity } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useTheme } from '../theme/ThemeContext';
import AnomalyMiniChart from './AnomalyMiniChart';

export default function AnomalyCard({ item, onPress }) {
  const { theme } = useTheme();

  // Determine badge colors based on severity
  let badgeColor = theme.danger;
  let badgeBg = theme.dangerBg;
  let badgeBorder = theme.dangerBorder;

  if (item.severity === 'Medium') {
    badgeColor = theme.warning;
    badgeBg = theme.warningBg;
    badgeBorder = theme.warningBorder;
  } else if (item.severity === 'Low') {
    badgeColor = theme.success;
    badgeBg = theme.successBg;
    badgeBorder = theme.successBorder;
  }

  return (
    <TouchableOpacity
      style={[
        styles.card,
        {
          backgroundColor: theme.cardBg,
          borderColor: theme.cardBorder,
        },
      ]}
      onPress={() => onPress(item)}
      activeOpacity={0.7}
      accessibilityRole="button"
      accessibilityLabel={`Anomaly on ${item.date} ${item.time}`}
    >
      {/* Top Header: Date/Time & Severity Badge */}
      <View style={styles.headerRow}>
        <View style={styles.timeTag}>
          <Ionicons name="calendar-outline" size={13} color={theme.textSecondary} />
          <Text style={[styles.dateText, { color: theme.textPrimary }]}>
            {item.date}, {item.time}
          </Text>
          {item.reviewed && (
            <View style={[styles.reviewedChip, { backgroundColor: theme.cardHover }]}>
              <Ionicons name="checkmark-circle" size={11} color={theme.success} />
              <Text style={[styles.reviewedText, { color: theme.textMuted }]}>Reviewed</Text>
            </View>
          )}
        </View>

        <View
          style={[
            styles.severityBadge,
            { backgroundColor: badgeBg, borderColor: badgeBorder },
          ]}
        >
          <Text style={[styles.severityText, { color: badgeColor }]}>
            +{item.deviationPercent}% · {item.severity}
          </Text>
        </View>
      </View>

      {/* Middle Row: Comparison numbers & Mini Chart */}
      <View style={styles.contentRow}>
        <View style={styles.dataCol}>
          <View style={styles.metricPair}>
            <Text style={[styles.metricLabel, { color: theme.textSecondary }]}>Actual:</Text>
            <Text style={[styles.actualValue, { color: theme.textPrimary }]}>
              {item.actualDemand.toLocaleString()} <Text style={styles.unit}>MW</Text>
            </Text>
          </View>

          <View style={styles.metricPair}>
            <Text style={[styles.metricLabel, { color: theme.textSecondary }]}>Expected:</Text>
            <Text style={[styles.expectedValue, { color: theme.textMuted }]}>
              {item.expectedDemand.toLocaleString()} <Text style={styles.unit}>MW</Text>
            </Text>
          </View>
        </View>

        {/* Mini Chart */}
        <View style={styles.chartCol}>
          <AnomalyMiniChart
            trend={item.trend}
            expectedTrend={item.expectedTrend}
            isHigh={item.severity === 'High'}
          />
        </View>
      </View>

      {/* Bottom Bar: Anomaly Score Bar 0 to 1 */}
      <View style={styles.scoreRow}>
        <View style={styles.scoreLabelRow}>
          <Text style={[styles.scoreTitle, { color: theme.textMuted }]}>
            Anomaly Score:
          </Text>
          <Text style={[styles.scoreValue, { color: badgeColor }]}>
            {item.score.toFixed(2)} / 1.00
          </Text>
        </View>

        <View style={[styles.scoreTrack, { backgroundColor: theme.cardHover }]}>
          <View
            style={[
              styles.scoreFill,
              {
                width: `${Math.min(item.score * 100, 100)}%`,
                backgroundColor: badgeColor,
              },
            ]}
          />
        </View>
      </View>
    </TouchableOpacity>
  );
}

const styles = StyleSheet.create({
  card: {
    borderRadius: 14,
    borderWidth: 1,
    padding: 14,
    marginBottom: 12,
  },
  headerRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 10,
  },
  timeTag: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  dateText: {
    fontSize: 13,
    fontWeight: '700',
    fontFamily: 'monospace',
  },
  reviewedChip: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingHorizontal: 6,
    paddingVertical: 2,
    borderRadius: 6,
    gap: 3,
  },
  reviewedText: {
    fontSize: 10,
    fontWeight: '600',
  },
  severityBadge: {
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 6,
    borderWidth: 1,
  },
  severityText: {
    fontSize: 11,
    fontWeight: '700',
  },
  contentRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 12,
  },
  dataCol: {
    gap: 4,
  },
  metricPair: {
    flexDirection: 'row',
    alignItems: 'baseline',
    gap: 6,
  },
  metricLabel: {
    fontSize: 12,
    width: 60,
  },
  actualValue: {
    fontSize: 16,
    fontWeight: '800',
    fontFamily: 'monospace',
  },
  expectedValue: {
    fontSize: 14,
    fontWeight: '600',
    fontFamily: 'monospace',
  },
  unit: {
    fontSize: 11,
    fontWeight: '500',
  },
  chartCol: {
    alignItems: 'flex-end',
  },
  scoreRow: {
    gap: 4,
  },
  scoreLabelRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  scoreTitle: {
    fontSize: 11,
    fontWeight: '500',
  },
  scoreValue: {
    fontSize: 11,
    fontWeight: '700',
    fontFamily: 'monospace',
  },
  scoreTrack: {
    height: 5,
    borderRadius: 3,
    overflow: 'hidden',
  },
  scoreFill: {
    height: '100%',
    borderRadius: 3,
  },
});
