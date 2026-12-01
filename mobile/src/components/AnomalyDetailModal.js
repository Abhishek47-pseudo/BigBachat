import React, { useState, useEffect } from 'react';
import { View, Text, StyleSheet, Modal, TouchableOpacity, ScrollView } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useTheme } from '../theme/ThemeContext';
import { useSafeAreaInsets } from 'react-native-safe-area-context';
import Svg, { Path, Line, Circle } from 'react-native-svg';
import { submitPrivacyFeedback, analyzeAnomalyDetail } from '../services/api';

export default function AnomalyDetailModal({
  visible,
  anomaly,
  onClose,
  onExplainAnomaly,
  onToggleReviewed,
}) {
  const { theme, isDark } = useTheme();
  const insets = useSafeAreaInsets();
  const [feedbackLabel, setFeedbackLabel] = useState(null);
  const [feedbackStatus, setFeedbackStatus] = useState('');
  const [investigation, setInvestigation] = useState(null);

  useEffect(() => {
    let active = true;
    if (visible && anomaly) {
      setFeedbackLabel(null);
      setFeedbackStatus('');
      analyzeAnomalyDetail({
        id: anomaly.id ? String(anomaly.id) : undefined,
        date: anomaly.date,
        time: anomaly.time,
        actualDemand: Number(anomaly.actualDemand || 0),
        expectedDemand: Number(anomaly.expectedDemand || 0),
        deviationPercent: anomaly.deviationPercent,
        severity: anomaly.severity,
        zScore: anomaly.zScore || 0,
      })
        .then(res => {
          if (active && res) setInvestigation(res);
        })
        .catch(() => {});
    } else {
      setInvestigation(null);
    }
    return () => { active = false; };
  }, [visible, anomaly?.id]);

  if (!anomaly) return null;

  const handleFeedback = async (label) => {
    setFeedbackLabel(label);
    setFeedbackStatus('Saving...');
    try {
      await submitPrivacyFeedback({
        targetType: 'anomaly',
        targetId: String(anomaly.id || anomaly.fullTimestamp || 'anomaly_item'),
        label,
        consentGranted: true,
        reasonCategory: label === 'expected' ? 'known_appliance_or_event' : 'unexpected_spike',
      });
      setFeedbackStatus(`Saved as "${label}" (anonymised, advisory only)`);
    } catch (e) {
      setFeedbackStatus('Could not save feedback right now.');
    }
  };

  // Chart values
  const trend = anomaly.trend || [];
  const expectedTrend = anomaly.expectedTrend || [];
  const allVals = [...trend, ...expectedTrend];
  const minVal = Math.min(...allVals) * 0.96;
  const maxVal = Math.max(...allVals) * 1.04;
  const chartW = 310;
  const chartH = 120;

  const getX = i => (i / (trend.length - 1)) * (chartW - 24) + 12;
  const getY = v => chartH - 16 - ((v - minVal) / (maxVal - minVal)) * (chartH - 32);

  let pathActual = '';
  let pathExp = '';

  trend.forEach((v, i) => {
    const x = getX(i);
    const y = getY(v);
    if (i === 0) pathActual = `M ${x} ${y}`;
    else pathActual += ` L ${x} ${y}`;
  });

  expectedTrend.forEach((v, i) => {
    const x = getX(i);
    const y = getY(v);
    if (i === 0) pathExp = `M ${x} ${y}`;
    else pathExp += ` L ${x} ${y}`;
  });

  const peakIdx = trend.indexOf(Math.max(...trend));

  return (
    <Modal visible={visible} transparent animationType="slide" onRequestClose={onClose}>
      <TouchableOpacity
        style={[styles.overlay, { backgroundColor: theme.modalOverlay }]}
        activeOpacity={1}
        onPress={onClose}
      >
        <View
          style={[
            styles.sheet,
            {
              backgroundColor: theme.cardBg,
              borderColor: theme.cardBorder,
              paddingBottom: Math.max(insets.bottom + 16, 32),
            },
          ]}
          onStartShouldSetResponder={() => true}
        >
          {/* Grab Handle */}
          <View style={[styles.dragHandle, { backgroundColor: theme.textMuted }]} />

          {/* Header */}
          <View style={styles.header}>
            <View>
              <Text style={[styles.title, { color: theme.textPrimary }]}>Energy Spike &amp; Waste Investigation</Text>
              <Text style={[styles.subtitle, { color: theme.textSecondary }]}>
                {anomaly.fullTimestamp} · {anomaly.dayOfWeek}
              </Text>
            </View>
            <TouchableOpacity onPress={onClose} style={styles.closeBtn}>
              <Ionicons name="close" size={22} color={theme.textSecondary} />
            </TouchableOpacity>
          </View>

          <ScrollView showsVerticalScrollIndicator={false} contentContainerStyle={styles.scrollBody}>
            {/* Deviation KPI Callout */}
            <View
              style={[
                styles.kpiCallout,
                {
                  backgroundColor: anomaly.severity === 'High' ? theme.dangerBg : theme.warningBg,
                  borderColor: anomaly.severity === 'High' ? theme.dangerBorder : theme.warningBorder,
                },
              ]}
            >
              <View>
                <Text
                  style={[
                    styles.calloutDelta,
                    { color: anomaly.severity === 'High' ? theme.danger : theme.warning },
                  ]}
                >
                  +{anomaly.deviationPercent}% Above Normal Target
                </Text>
                <Text style={[styles.calloutDiff, { color: theme.textPrimary }]}>
                  {anomaly.actualDemand.toLocaleString()} kWh (Used) vs {anomaly.expectedDemand.toLocaleString()} kWh (Eco-Target)
                </Text>
              </View>
              <View style={styles.scorePill}>
                <Text style={[styles.scorePillText, { color: theme.textPrimary }]}>
                  Spike Risk: {anomaly.score.toFixed(2)}
                </Text>
              </View>
            </View>

            {/* Comparison Chart */}
            <View style={[styles.chartContainer, { backgroundColor: theme.cardHover, borderColor: theme.cardBorder }]}>
              <Text style={[styles.sectionTitle, { color: theme.textSecondary }]}>
                Power Surge Window (Before &amp; After)
              </Text>
              <View style={{ width: chartW, height: chartH, alignSelf: 'center', marginTop: 8 }}>
                <Svg width={chartW} height={chartH}>
                  {/* Grid baseline */}
                  <Line x1="0" y1={chartH - 12} x2={chartW} y2={chartH - 12} stroke={theme.chartGrid} strokeWidth="1" />
                  <Line x1="0" y1={chartH / 2} x2={chartW} y2={chartH / 2} stroke={theme.chartGrid} strokeWidth="1" strokeDasharray="3 3" />

                  {/* Expected line (dashed) */}
                  <Path d={pathExp} fill="none" stroke={theme.textMuted} strokeWidth="2" strokeDasharray="4 4" />

                  {/* Actual line */}
                  <Path
                    d={pathActual}
                    fill="none"
                    stroke={anomaly.severity === 'High' ? theme.danger : theme.warning}
                    strokeWidth="2.8"
                    strokeLinecap="round"
                  />

                  {/* Peak circle */}
                  <Circle
                    cx={getX(peakIdx)}
                    cy={getY(trend[peakIdx])}
                    r={6}
                    fill={anomaly.severity === 'High' ? theme.danger : theme.warning}
                    stroke={theme.cardBg}
                    strokeWidth="2"
                  />
                </Svg>
              </View>

              <View style={styles.chartLegend}>
                <View style={styles.legendItem}>
                  <View style={[styles.legendBar, { backgroundColor: anomaly.severity === 'High' ? theme.danger : theme.warning }]} />
                  <Text style={[styles.legendTxt, { color: theme.textSecondary }]}>Actual Power Used</Text>
                </View>
                <View style={styles.legendItem}>
                  <View style={[styles.legendDashedBar, { borderColor: theme.textMuted }]} />
                  <Text style={[styles.legendTxt, { color: theme.textSecondary }]}>Normal Eco-Target</Text>
                </View>
              </View>
            </View>

            {/* Energy Summary During Spike */}
            <View style={[styles.contextCard, { backgroundColor: theme.cardBgElevated, borderColor: theme.cardBorder }]}>
              <Text style={[styles.sectionTitle, { color: theme.textSecondary }]}>Energy Summary During Surge</Text>

              <View style={styles.statGrid}>
                <View style={styles.statCol}>
                  <Text style={[styles.statLabel, { color: theme.textMuted }]}>Normal 24h Average</Text>
                  <Text style={[styles.statVal, { color: theme.textPrimary }]}>{anomaly.rollingMean} kWh</Text>
                </View>
                <View style={styles.statCol}>
                  <Text style={[styles.statLabel, { color: theme.textMuted }]}>Typical Fluctuation</Text>
                  <Text style={[styles.statVal, { color: theme.textPrimary }]}>±{anomaly.rollingStd} kWh</Text>
                </View>
              </View>

              <View style={[styles.statGrid, { marginTop: 10 }]}>
                <View style={styles.statCol}>
                  <Text style={[styles.statLabel, { color: theme.textMuted }]}>Surge Intensity</Text>
                  <Text style={[styles.statVal, { color: theme.danger }]}>+{anomaly.zScore}x unusual</Text>
                </View>
                <View style={styles.statCol}>
                  <Text style={[styles.statLabel, { color: theme.textMuted }]}>Status</Text>
                  <Text style={[styles.statVal, { color: anomaly.reviewed ? theme.success : theme.warning }]}>
                    {anomaly.reviewed ? 'Reviewed & Saved' : 'Action Recommended'}
                  </Text>
                </View>
              </View>
            </View>

            {/* Phase 23: Contributing Signals & Source Provenance */}
            {investigation && (
              <View style={[styles.contextCard, { backgroundColor: theme.cardBgElevated, borderColor: theme.cardBorder }]}>
                <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                  <Text style={[styles.sectionTitle, { color: theme.textSecondary }]}>
                    Signal Investigation
                  </Text>
                  <Text style={{ fontSize: 10, fontWeight: '700', color: theme.primary, textTransform: 'uppercase' }}>
                    {investigation.observationType || 'observed'}
                  </Text>
                </View>
                {(investigation.contributingSignals || []).slice(0, 3).map((sig, idx) => (
                  <View key={idx} style={{ paddingVertical: 4, borderTopWidth: idx > 0 ? 0.5 : 0, borderTopColor: theme.cardBorder }}>
                    <Text style={{ fontSize: 12, fontWeight: '600', color: theme.textPrimary }}>
                      {sig.signal}: {sig.value}
                    </Text>
                    {!!sig.detail && (
                      <Text style={{ fontSize: 11, color: theme.textMuted }}>{sig.detail}</Text>
                    )}
                  </View>
                ))}
                {investigation.feedbackSummary && (
                  <Text style={{ fontSize: 10, color: theme.textMuted, marginTop: 6 }}>
                    Advisory feedback: {investigation.feedbackSummary.totalResponses || 0} responses (not treated as ground truth)
                  </Text>
                )}
              </View>
            )}

            {/* Actions */}
            <View style={styles.actionButtons}>
              <TouchableOpacity
                style={[styles.primaryActionBtn, { backgroundColor: theme.primary }]}
                onPress={() => {
                  onClose();
                  onExplainAnomaly(anomaly.explanationQuery);
                }}
                activeOpacity={0.8}
              >
                <Ionicons name="sparkles" size={18} color="#FFFFFF" />
                <Text style={styles.primaryActionText}>Ask BigBachat AI: How to Cut Costs &amp; Fix</Text>
              </TouchableOpacity>

              <TouchableOpacity
                style={[
                  styles.secondaryActionBtn,
                  {
                    backgroundColor: theme.cardHover,
                    borderColor: theme.cardBorder,
                  },
                ]}
                onPress={() => onToggleReviewed(anomaly.id)}
                activeOpacity={0.8}
              >
                <Ionicons
                  name={anomaly.reviewed ? 'refresh' : 'checkmark-done'}
                  size={18}
                  color={theme.textPrimary}
                />
                <Text style={[styles.secondaryActionText, { color: theme.textPrimary }]}>
                  {anomaly.reviewed ? 'Mark as Unreviewed' : 'Mark as Reviewed & Saved'}
                </Text>
              </TouchableOpacity>

              {/* Phase 23: Privacy-Aware Expected / Unexpected Feedback */}
              <View style={{ marginTop: 10, paddingTop: 10, borderTopWidth: 0.5, borderTopColor: theme.cardBorder }}>
                <Text style={{ fontSize: 12, fontWeight: '700', color: theme.textSecondary, marginBottom: 6 }}>
                  Was this spike expected? (Anonymised feedback)
                </Text>
                <View style={{ flexDirection: 'row', gap: 8 }}>
                  <TouchableOpacity
                    style={[
                      styles.secondaryActionBtn,
                      {
                        flex: 1,
                        backgroundColor: feedbackLabel === 'expected' ? theme.primaryLight : theme.cardHover,
                        borderColor: feedbackLabel === 'expected' ? theme.primary : theme.cardBorder,
                      },
                    ]}
                    onPress={() => handleFeedback('expected')}
                  >
                    <Text style={{ fontSize: 12, fontWeight: '700', color: theme.textPrimary }}>Expected</Text>
                  </TouchableOpacity>
                  <TouchableOpacity
                    style={[
                      styles.secondaryActionBtn,
                      {
                        flex: 1,
                        backgroundColor: feedbackLabel === 'unexpected' ? theme.dangerBg : theme.cardHover,
                        borderColor: feedbackLabel === 'unexpected' ? theme.dangerBorder : theme.cardBorder,
                      },
                    ]}
                    onPress={() => handleFeedback('unexpected')}
                  >
                    <Text style={{ fontSize: 12, fontWeight: '700', color: theme.textPrimary }}>Unexpected</Text>
                  </TouchableOpacity>
                </View>
                {!!feedbackStatus && (
                  <Text style={{ fontSize: 11, color: theme.textMuted, marginTop: 6 }}>{feedbackStatus}</Text>
                )}
              </View>
            </View>
          </ScrollView>
        </View>
      </TouchableOpacity>
    </Modal>
  );
}

const styles = StyleSheet.create({
  overlay: {
    flex: 1,
    justifyContent: 'flex-end',
  },
  sheet: {
    borderTopLeftRadius: 24,
    borderTopRightRadius: 24,
    borderTopWidth: 1,
    borderLeftWidth: 1,
    borderRightWidth: 1,
    maxHeight: '85%',
    paddingHorizontal: 20,
    paddingTop: 12,
    paddingBottom: 32,
  },
  dragHandle: {
    width: 38,
    height: 4,
    borderRadius: 2,
    alignSelf: 'center',
    marginBottom: 14,
    opacity: 0.5,
  },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 16,
  },
  title: {
    fontSize: 18,
    fontWeight: '800',
  },
  subtitle: {
    fontSize: 12,
    marginTop: 2,
  },
  closeBtn: {
    padding: 6,
  },
  scrollBody: {
    gap: 14,
  },
  kpiCallout: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    padding: 14,
    borderRadius: 12,
    borderWidth: 1,
  },
  calloutDelta: {
    fontSize: 16,
    fontWeight: '800',
    fontFamily: 'monospace',
  },
  calloutDiff: {
    fontSize: 12,
    marginTop: 3,
    fontWeight: '500',
  },
  scorePill: {
    paddingHorizontal: 10,
    paddingVertical: 4,
    borderRadius: 8,
    backgroundColor: 'rgba(255, 255, 255, 0.15)',
  },
  scorePillText: {
    fontSize: 12,
    fontWeight: '700',
    fontFamily: 'monospace',
  },
  chartContainer: {
    borderRadius: 12,
    borderWidth: 1,
    padding: 12,
  },
  sectionTitle: {
    fontSize: 12,
    fontWeight: '700',
    letterSpacing: 0.3,
    textTransform: 'uppercase',
  },
  chartLegend: {
    flexDirection: 'row',
    justifyContent: 'center',
    gap: 16,
    marginTop: 8,
  },
  legendItem: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  legendBar: {
    width: 14,
    height: 3,
    borderRadius: 2,
  },
  legendDashedBar: {
    width: 14,
    height: 0,
    borderTopWidth: 2,
    borderStyle: 'dashed',
  },
  legendTxt: {
    fontSize: 11,
    fontWeight: '500',
  },
  contextCard: {
    borderRadius: 12,
    borderWidth: 1,
    padding: 14,
  },
  statGrid: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    marginTop: 8,
  },
  statCol: {
    flex: 1,
  },
  statLabel: {
    fontSize: 11,
    fontWeight: '500',
  },
  statVal: {
    fontSize: 14,
    fontWeight: '700',
    fontFamily: 'monospace',
    marginTop: 2,
  },
  actionButtons: {
    gap: 10,
    marginTop: 8,
  },
  primaryActionBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
    paddingVertical: 14,
    borderRadius: 12,
  },
  primaryActionText: {
    color: '#FFFFFF',
    fontSize: 14,
    fontWeight: '700',
  },
  secondaryActionBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
    paddingVertical: 12,
    borderRadius: 12,
    borderWidth: 1,
  },
  secondaryActionText: {
    fontSize: 13,
    fontWeight: '600',
  },
});
