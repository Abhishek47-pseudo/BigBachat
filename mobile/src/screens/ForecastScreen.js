import React, { useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TouchableOpacity,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useTheme } from '../theme/ThemeContext';
import Header from '../components/Header';
import SegmentedControl from '../components/SegmentedControl';
import ForecastChart from '../components/ForecastChart';
import { FORECAST_DATA, MODEL_INFO } from '../data/mockData';
import { getForecastInsightsAI } from '../services/api';

export default function ForecastScreen() {
  const { theme } = useTheme();
  const [range, setRange] = useState('24h');
  const [viewMode, setViewMode] = useState('chart'); // 'chart' | 'table'
  const [modelInfoExpanded, setModelInfoExpanded] = useState(false);
  const [aiInsights, setAiInsights] = useState(null);
  const [loadingInsights, setLoadingInsights] = useState(false);

  const rangeOptions = [
    { label: '24 Hours', value: '24h' },
    { label: '48 Hours', value: '48h' },
    { label: '7 Days', value: '7d' },
  ];

  const currentDataset = FORECAST_DATA[range] || FORECAST_DATA['24h'];
  const { summary, points } = currentDataset;

  return (
    <View style={[styles.container, { backgroundColor: theme.bg }]}>
      <Header title="Demand Forecast" subtitle="Predictive load models (XGBoost)" showStatus={false} />

      <ScrollView
        style={styles.scrollArea}
        contentContainerStyle={styles.scrollContent}
        showsVerticalScrollIndicator={false}
      >
        {/* Controls Row: Segmented Range + View Mode Toggle */}
        <View style={styles.controlsRow}>
          <View style={{ flex: 1 }}>
            <SegmentedControl
              options={rangeOptions}
              selected={range}
              onSelect={val => setRange(val)}
            />
          </View>
          <TouchableOpacity
            style={[
              styles.viewToggleBtn,
              {
                backgroundColor: theme.cardHover,
                borderColor: theme.cardBorder,
              },
            ]}
            onPress={() => setViewMode(viewMode === 'chart' ? 'table' : 'chart')}
            accessibilityLabel="Switch View Mode"
          >
            <Ionicons
              name={viewMode === 'chart' ? 'list-outline' : 'trending-up-outline'}
              size={18}
              color={theme.accent}
            />
          </TouchableOpacity>
        </View>

        {/* Main Forecast Card */}
        <View
          style={[
            styles.card,
            {
              backgroundColor: theme.cardBg,
              borderColor: theme.cardBorder,
            },
          ]}
        >
          <View style={styles.cardHeader}>
            <View>
              <Text style={[styles.cardTitle, { color: theme.textPrimary }]}>
                {range.toUpperCase()} Projected Grid Demand
              </Text>
              <Text style={[styles.cardSubtitle, { color: theme.textMuted }]}>
                Solid = Actuals · Dashed = XGBoost · Band = 90% Confidence
              </Text>
            </View>
          </View>

          {viewMode === 'chart' ? (
            <ForecastChart points={points} height={210} />
          ) : (
            /* Hourly List Table View */
            <View style={styles.tableView}>
              <View style={[styles.tableHeaderRow, { borderBottomColor: theme.cardBorder }]}>
                <Text style={[styles.thText, { color: theme.textMuted, flex: 1.2 }]}>Time Window</Text>
                <Text style={[styles.thText, { color: theme.textMuted, flex: 1, textAlign: 'right' }]}>Demand</Text>
                <Text style={[styles.thText, { color: theme.textMuted, flex: 1.4, textAlign: 'right' }]}>Confidence</Text>
              </View>
              {points.map((p, idx) => {
                const val = p.forecast !== undefined ? p.forecast : p.actual;
                return (
                  <View
                    key={idx}
                    style={[
                      styles.tableRow,
                      { borderBottomColor: theme.cardBorder },
                      p.isNow && { backgroundColor: theme.primaryLight },
                    ]}
                  >
                    <View style={{ flex: 1.2, flexDirection: 'row', alignItems: 'center', gap: 4 }}>
                      <Text style={[styles.tdTime, { color: theme.textPrimary }]}>{p.time}</Text>
                      {p.isNow && (
                        <View style={[styles.nowBadge, { backgroundColor: theme.primary }]}>
                          <Text style={styles.nowBadgeText}>NOW</Text>
                        </View>
                      )}
                    </View>
                    <Text style={[styles.tdVal, { color: p.forecast ? theme.accent : theme.textPrimary, flex: 1 }]}>
                      {val?.toLocaleString()} MW
                    </Text>
                    <Text style={[styles.tdBand, { color: theme.textSecondary, flex: 1.4 }]}>
                      {p.lower && p.upper ? `${p.lower.toLocaleString()} – ${p.upper.toLocaleString()}` : 'Historical'}
                    </Text>
                  </View>
                );
              })}
            </View>
          )}
        </View>

        {/* Summary Row */}
        <View style={styles.summaryRow}>
          {/* Peak */}
          <View style={[styles.summaryCard, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
            <View style={styles.summaryLabelRow}>
              <Ionicons name="flash-outline" size={14} color={theme.accent} />
              <Text style={[styles.summaryLabel, { color: theme.textMuted }]}>Forecast Peak</Text>
            </View>
            <Text style={[styles.summaryValue, { color: theme.textPrimary }]}>
              {summary.peakMW.toLocaleString()} <Text style={styles.summaryUnit}>MW</Text>
            </Text>
            <Text style={[styles.summarySub, { color: theme.textSecondary }]}>
              At {summary.peakTime}
            </Text>
          </View>

          {/* Average */}
          <View style={[styles.summaryCard, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
            <View style={styles.summaryLabelRow}>
              <Ionicons name="analytics-outline" size={14} color={theme.primary} />
              <Text style={[styles.summaryLabel, { color: theme.textMuted }]}>Forecast Avg</Text>
            </View>
            <Text style={[styles.summaryValue, { color: theme.textPrimary }]}>
              {summary.averageMW.toLocaleString()} <Text style={styles.summaryUnit}>MW</Text>
            </Text>
            <Text style={[styles.summarySub, { color: theme.textSecondary }]}>
              Mean active load
            </Text>
          </View>

          {/* Expected Change */}
          <View style={[styles.summaryCard, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
            <View style={styles.summaryLabelRow}>
              <Ionicons name="trending-up" size={14} color={theme.warning} />
              <Text style={[styles.summaryLabel, { color: theme.textMuted }]}>vs. Yesterday</Text>
            </View>
            <Text style={[styles.summaryValue, { color: theme.warning }]}>
              +{summary.changePercent}%
            </Text>
            <Text style={[styles.summarySub, { color: theme.textSecondary }]}>
              Load growth
            </Text>
          </View>
        </View>

        {/* Collapsible Model Info Section */}
        <View
          style={[
            styles.collapsibleCard,
            {
              backgroundColor: theme.cardBg,
              borderColor: theme.cardBorder,
            },
          ]}
        >
          <TouchableOpacity
            style={styles.collapsibleHeader}
            onPress={() => setModelInfoExpanded(!modelInfoExpanded)}
            activeOpacity={0.7}
          >
            <View style={styles.collapsibleTitleRow}>
              <View style={[styles.modelIcon, { backgroundColor: theme.accentSoft }]}>
                <Ionicons name="hardware-chip-outline" size={18} color={theme.accent} />
              </View>
              <View>
                <Text style={[styles.modelTitle, { color: theme.textPrimary }]}>
                  Model Info &amp; Accuracy Metrics
                </Text>
                <Text style={[styles.modelSubtitle, { color: theme.textSecondary }]}>
                  {MODEL_INFO.name} · {MODEL_INFO.lastTrained}
                </Text>
              </View>
            </View>
            <Ionicons
              name={modelInfoExpanded ? 'chevron-up' : 'chevron-down'}
              size={18}
              color={theme.textSecondary}
            />
          </TouchableOpacity>

          {modelInfoExpanded && (
            <View style={[styles.modelDetails, { borderTopColor: theme.cardBorder }]}>
              <Text style={[styles.modelDesc, { color: theme.textSecondary }]}>
                {MODEL_INFO.type}. Incorporates weather covariates, calendar features, and dynamic lag terms.
              </Text>

              {/* Metrics Grid */}
              <View style={styles.metricsRow}>
                <View style={[styles.metricChip, { backgroundColor: theme.cardHover }]}>
                  <Text style={[styles.metricChipLabel, { color: theme.textMuted }]}>MAE</Text>
                  <Text style={[styles.metricChipVal, { color: theme.textPrimary }]}>{MODEL_INFO.mae}</Text>
                </View>

                <View style={[styles.metricChip, { backgroundColor: theme.cardHover }]}>
                  <Text style={[styles.metricChipLabel, { color: theme.textMuted }]}>RMSE</Text>
                  <Text style={[styles.metricChipVal, { color: theme.textPrimary }]}>{MODEL_INFO.rmse}</Text>
                </View>

                <View style={[styles.metricChip, { backgroundColor: theme.cardHover }]}>
                  <Text style={[styles.metricChipLabel, { color: theme.textMuted }]}>MAPE</Text>
                  <Text style={[styles.metricChipVal, { color: theme.success }]}>{MODEL_INFO.mape}</Text>
                </View>
              </View>

              <View style={[styles.baselineNote, { backgroundColor: theme.successBg }]}>
                <Ionicons name="shield-checkmark" size={14} color={theme.success} />
                <Text style={[styles.baselineText, { color: theme.textPrimary }]}>
                  {MODEL_INFO.baselineComparison}
                </Text>
              </View>
            </View>
          )}
        </View>

        {/* AI Load Advisory & Tariff Optimization Card */}
        <View
          style={[
            styles.collapsibleCard,
            {
              backgroundColor: theme.cardBg,
              borderColor: theme.primaryBorder,
            },
          ]}
        >
          <View style={styles.collapsibleHeader}>
            <View style={styles.collapsibleTitleRow}>
              <View style={[styles.modelIcon, { backgroundColor: theme.primaryLight }]}>
                <Ionicons name="sparkles" size={18} color={theme.primary} />
              </View>
              <View>
                <Text style={[styles.modelTitle, { color: theme.textPrimary }]}>
                  AI Peak Advisory &amp; Tariff Optimization
                </Text>
                <Text style={[styles.modelSubtitle, { color: theme.textSecondary }]}>
                  Powered by Groq LLM &amp; Tariff Schedule FY25
                </Text>
              </View>
            </View>
          </View>

          <View style={{ paddingHorizontal: 16, paddingBottom: 16, paddingTop: 4, gap: 10 }}>
            {aiInsights ? (
              <View style={{ gap: 10 }}>
                <View style={[styles.baselineNote, { backgroundColor: theme.cardHover }]}>
                  <Ionicons name="alert-circle-outline" size={16} color={theme.warning} />
                  <Text style={[styles.baselineText, { color: theme.textPrimary }]}>
                    {aiInsights.peakRiskAssessment}
                  </Text>
                </View>

                <View style={{ gap: 4 }}>
                  <Text style={{ fontSize: 12, fontWeight: '700', color: theme.accent }}>
                    RECOMMENDED LOAD-SHIFTING
                  </Text>
                  <Text style={{ fontSize: 13, color: theme.textPrimary, lineHeight: 18 }}>
                    {aiInsights.recommendedShiftingHours}
                  </Text>
                </View>

                <View style={{ gap: 4 }}>
                  <Text style={{ fontSize: 12, fontWeight: '700', color: theme.success }}>
                    TARIFF IMPACT &amp; SAVINGS
                  </Text>
                  <Text style={{ fontSize: 13, color: theme.textSecondary, lineHeight: 18 }}>
                    {aiInsights.tariffImpact}
                  </Text>
                </View>

                {aiInsights.operationalChecklist && (
                  <View style={{ gap: 4, marginTop: 4 }}>
                    <Text style={{ fontSize: 12, fontWeight: '700', color: theme.textMuted }}>
                      ACTION CHECKLIST:
                    </Text>
                    {aiInsights.operationalChecklist.map((item, idx) => (
                      <View key={idx} style={{ flexDirection: 'row', alignItems: 'flex-start', gap: 6 }}>
                        <Ionicons name="checkmark-circle-outline" size={14} color={theme.primary} style={{ marginTop: 2 }} />
                        <Text style={{ flex: 1, fontSize: 12, color: theme.textPrimary, lineHeight: 17 }}>
                          {item}
                        </Text>
                      </View>
                    ))}
                  </View>
                )}
              </View>
            ) : (
              <TouchableOpacity
                style={{
                  backgroundColor: theme.primary,
                  paddingVertical: 10,
                  borderRadius: 10,
                  flexDirection: 'row',
                  alignItems: 'center',
                  justifyContent: 'center',
                  gap: 8,
                }}
                disabled={loadingInsights}
                onPress={async () => {
                  setLoadingInsights(true);
                  try {
                    const data = await getForecastInsightsAI(range, summary);
                    setAiInsights(data);
                  } catch (e) {
                    setAiInsights({
                      peakRiskAssessment: `Peak load of ${summary.peakMW} MW at ${summary.peakTime} exceeds day-ahead baseline.`,
                      recommendedShiftingHours: 'Shift discretionary loads to 02:00–06:00 and 11:00–14:00.',
                      tariffImpact: 'Mitigates +25% ToD peak surcharges between 18:00 and 22:00.',
                      operationalChecklist: [
                        'Pre-cool facility before 17:00',
                        'Dispatch BESS battery storage during 18:30 ramp',
                        'Confirm spinning reserve at Western Substation',
                      ],
                    });
                  } finally {
                    setLoadingInsights(false);
                  }
                }}
              >
                <Ionicons name="bulb-outline" size={16} color="#FFFFFF" />
                <Text style={{ color: '#FFFFFF', fontWeight: '700', fontSize: 13 }}>
                  {loadingInsights ? 'Analyzing Forecast...' : 'Generate AI Peak Advisory'}
                </Text>
              </TouchableOpacity>
            )}
          </View>
        </View>
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
  },
  scrollArea: {
    flex: 1,
  },
  scrollContent: {
    padding: 16,
    paddingBottom: 36,
    gap: 14,
  },
  controlsRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
  },
  viewToggleBtn: {
    width: 40,
    height: 38,
    borderRadius: 10,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  card: {
    borderRadius: 14,
    borderWidth: 1,
    padding: 16,
  },
  cardHeader: {
    marginBottom: 8,
  },
  cardTitle: {
    fontSize: 14,
    fontWeight: '700',
  },
  cardSubtitle: {
    fontSize: 11,
    marginTop: 2,
  },
  summaryRow: {
    flexDirection: 'row',
    gap: 10,
  },
  summaryCard: {
    flex: 1,
    borderRadius: 12,
    borderWidth: 1,
    padding: 12,
    justifyContent: 'space-between',
  },
  summaryLabelRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    marginBottom: 6,
  },
  summaryLabel: {
    fontSize: 10,
    fontWeight: '600',
  },
  summaryValue: {
    fontSize: 15,
    fontWeight: '800',
    fontFamily: 'monospace',
  },
  summaryUnit: {
    fontSize: 10,
    fontWeight: '600',
  },
  summarySub: {
    fontSize: 10,
    marginTop: 2,
  },
  collapsibleCard: {
    borderRadius: 14,
    borderWidth: 1,
    overflow: 'hidden',
  },
  collapsibleHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    padding: 14,
  },
  collapsibleTitleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    flex: 1,
  },
  modelIcon: {
    width: 34,
    height: 34,
    borderRadius: 8,
    alignItems: 'center',
    justifyContent: 'center',
  },
  modelTitle: {
    fontSize: 13,
    fontWeight: '700',
  },
  modelSubtitle: {
    fontSize: 11,
    marginTop: 2,
  },
  modelDetails: {
    borderTopWidth: 1,
    padding: 14,
    gap: 12,
  },
  modelDesc: {
    fontSize: 12,
    lineHeight: 16,
  },
  metricsRow: {
    flexDirection: 'row',
    gap: 10,
  },
  metricChip: {
    flex: 1,
    padding: 10,
    borderRadius: 8,
    alignItems: 'center',
  },
  metricChipLabel: {
    fontSize: 10,
    fontWeight: '600',
  },
  metricChipVal: {
    fontSize: 14,
    fontWeight: '800',
    fontFamily: 'monospace',
    marginTop: 2,
  },
  baselineNote: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    padding: 10,
    borderRadius: 8,
  },
  baselineText: {
    fontSize: 11,
    fontWeight: '600',
  },
  tableView: {
    marginTop: 8,
  },
  tableHeaderRow: {
    flexDirection: 'row',
    paddingBottom: 8,
    borderBottomWidth: 1,
  },
  thText: {
    fontSize: 11,
    fontWeight: '700',
  },
  tableRow: {
    flexDirection: 'row',
    alignItems: 'center',
    paddingVertical: 8,
    borderBottomWidth: 1,
  },
  tdTime: {
    fontSize: 12,
    fontFamily: 'monospace',
  },
  tdVal: {
    fontSize: 12,
    fontWeight: '700',
    fontFamily: 'monospace',
    textAlign: 'right',
  },
  tdBand: {
    fontSize: 11,
    fontFamily: 'monospace',
    textAlign: 'right',
  },
  nowBadge: {
    paddingHorizontal: 4,
    paddingVertical: 1,
    borderRadius: 4,
  },
  nowBadgeText: {
    color: '#FFFFFF',
    fontSize: 8,
    fontWeight: '800',
  },
});
