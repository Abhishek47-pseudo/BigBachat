import React, { useState, useEffect } from 'react';
import {
  View,
  Text,
  StyleSheet,
  TouchableOpacity,
  ActivityIndicator,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useTheme } from '../theme/ThemeContext';
import { getBillingEstimate, simulateBilling, getBillingChangeExplanation } from '../services/api';

export default function BillEstimatorCard({
  meterId = 'MTR-001',
  onAskAssistant,
}) {
  const { theme } = useTheme();
  const [loading, setLoading] = useState(true);
  const [data, setData] = useState(null);
  const [budgetCap, setBudgetCap] = useState(2500);
  const [isEditingBudget, setIsEditingBudget] = useState(false);
  const [showCostDetails, setShowCostDetails] = useState(false);
  const [billExplain, setBillExplain] = useState(null);

  // Selected appliances shifted outside peak hours
  const [shiftedAppliances, setShiftedAppliances] = useState([
    'washing_machine',
    'water_heater',
  ]);
  const [simulationResult, setSimulationResult] = useState(null);

  // Fetch billing estimate
  const fetchEstimate = async cap => {
    try {
      setLoading(true);
      const [res, explainRes] = await Promise.allSettled([
        getBillingEstimate(meterId, cap),
        getBillingChangeExplanation(meterId, cap),
      ]);
      if (res.status === 'fulfilled') {
        setData(res.value);
      }
      if (explainRes.status === 'fulfilled' && explainRes.value) {
        setBillExplain(explainRes.value);
      }
    } catch (err) {
      console.warn('Failed to load billing estimate:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchEstimate(budgetCap);
  }, [meterId, budgetCap]);

  // Recalculate appliance shifting simulation
  useEffect(() => {
    if (!data) return;
    const runSim = async () => {
      try {
        const res = await simulateBilling({
          currentProjectedKwh: data.projectedMonthKwh || 225.0,
          shiftedApplianceIds: shiftedAppliances,
          thermostatReductionKwh: 0,
          budgetCap,
        });
        setSimulationResult(res);
      } catch (err) {
        console.warn('Simulation error:', err);
      }
    };
    runSim();
  }, [shiftedAppliances, data, budgetCap]);

  const toggleAppliance = appId => {
    setShiftedAppliances(prev =>
      prev.includes(appId) ? prev.filter(id => id !== appId) : [...prev, appId]
    );
  };

  const handleBudgetChange = newCap => {
    setBudgetCap(newCap);
    setIsEditingBudget(false);
  };

  if (loading && !data) {
    return (
      <View
        style={[
          styles.container,
          {
            backgroundColor: theme.cardBg,
            borderColor: theme.cardBorder,
          },
        ]}
      >
        <View style={styles.loadingBox}>
          <ActivityIndicator size="small" color={theme.primary} />
          <Text style={[styles.loadingText, { color: theme.textSecondary }]}>
            Calculating projected bill &amp; tariff slabs...
          </Text>
        </View>
      </View>
    );
  }

  const bill = data || {};
  const isTrendingLower = bill.trendDirection === 'lower';
  const deltaColor = isTrendingLower ? theme.success : theme.danger;
  const deltaBg = isTrendingLower ? theme.successBg : theme.dangerBg;
  const deltaBorder = isTrendingLower ? theme.successBorder : theme.dangerBorder;

  const currentSlabNum = bill.currentActiveSlab || 2;
  const slabs = bill.slabsBreakdown || [];

  // Budget calculations
  const projectedBill = bill.projectedMonthBill || 2012;
  const budgetRatio = Math.min(1.0, projectedBill / budgetCap);
  const isOverBudget = bill.budgetCeiling?.status === 'CRITICAL' || projectedBill > budgetCap;

  // Potential appliance shift savings (deterministic backend values prioritized)
  const applianceSavings = simulationResult?.totalSavingsRs ?? (bill.todAnalysis?.totalShiftingPotentialRs || 380);
  const optimizedBill = simulationResult?.simulatedBill ?? Math.max(0, Math.round(projectedBill - applianceSavings));

  return (
    <View
      style={[
        styles.container,
        {
          backgroundColor: theme.cardBg,
          borderColor: theme.cardBorder,
        },
      ]}
    >
      {/* 1. Header with Bachat Engine Brand */}
      <View style={styles.headerRow}>
        <View style={styles.headerLeft}>
          <View style={[styles.badgeIcon, { backgroundColor: theme.primaryLight }]}>
            <Ionicons name="calculator" size={18} color={theme.primary} />
          </View>
          <View>
            <View style={styles.titleWithBadge}>
              <Text style={[styles.cardTitle, { color: theme.textPrimary }]}>
                Live Bill Predictor
              </Text>
              <View style={[styles.bachatBadge, { backgroundColor: theme.primaryLight }]}>
                <Text style={[styles.bachatBadgeText, { color: theme.primary }]}>
                  BACHAT ENGINE
                </Text>
              </View>
            </View>
            <Text style={[styles.cardSubtitle, { color: theme.textSecondary }]}>
              Real-time SERC slab tracker &amp; month-end projection
            </Text>
          </View>
        </View>

        <TouchableOpacity
          style={[styles.budgetPill, { borderColor: theme.cardBorder }]}
          onPress={() => setIsEditingBudget(!isEditingBudget)}
          activeOpacity={0.7}
        >
          <Ionicons name="wallet-outline" size={13} color={theme.accent} />
          <Text style={[styles.budgetPillText, { color: theme.accent }]}>
            Cap: ₹{budgetCap}
          </Text>
        </TouchableOpacity>
      </View>

      {/* Budget Cap Selector (Collapsible) */}
      {isEditingBudget && (
        <View
          style={[
            styles.budgetPickerRow,
            { backgroundColor: theme.cardHover, borderColor: theme.cardBorder },
          ]}
        >
          <Text style={[styles.budgetPickerLabel, { color: theme.textSecondary }]}>
            Set Monthly Budget Target:
          </Text>
          <View style={styles.budgetChips}>
            {[2000, 2500, 3000, 3500].map(cap => (
              <TouchableOpacity
                key={cap}
                onPress={() => handleBudgetChange(cap)}
                style={[
                  styles.budgetChip,
                  {
                    backgroundColor: budgetCap === cap ? theme.primary : theme.cardBg,
                    borderColor: budgetCap === cap ? theme.primary : theme.cardBorder,
                  },
                ]}
              >
                <Text
                  style={[
                    styles.budgetChipText,
                    { color: budgetCap === cap ? '#FFFFFF' : theme.textPrimary },
                  ]}
                >
                  ₹{cap}
                </Text>
              </TouchableOpacity>
            ))}
          </View>
        </View>
      )}

      {/* 2. Hero Bill Projection Row */}
      <View
        style={[
          styles.heroBox,
          {
            backgroundColor: theme.cardHover,
            borderColor: theme.cardBorder,
          },
        ]}
      >
        <View style={styles.heroLeft}>
          <Text style={[styles.heroLabel, { color: theme.textSecondary }]}>
            Projected Month-End Bill
          </Text>
          <View style={styles.heroAmountRow}>
            <Text style={[styles.heroRupee, { color: theme.textPrimary }]}>₹</Text>
            <Text style={[styles.heroAmount, { color: theme.textPrimary }]}>
              {Math.round(projectedBill).toLocaleString()}
            </Text>
            <Text style={[styles.heroUnits, { color: theme.textMuted }]}>
              ({bill.projectedMonthKwh || 225} kWh)
            </Text>
          </View>

          {/* Previous Month Delta Pill */}
          <View
            style={[
              styles.trendPill,
              {
                backgroundColor: deltaBg,
                borderColor: deltaBorder,
              },
            ]}
          >
            <Ionicons
              name={isTrendingLower ? 'trending-down' : 'trending-up'}
              size={13}
              color={deltaColor}
            />
            <Text style={[styles.trendPillText, { color: deltaColor }]}>
              {bill.trendStatement || 'Trending ₹420 lower than last month (-17%)'}
            </Text>
          </View>
        </View>

        <View style={styles.heroRight}>
          <View style={styles.subStatBox}>
            <Text style={[styles.subStatLabel, { color: theme.textMuted }]}>
              Month-to-Date (Day {bill.daysElapsed || 19})
            </Text>
            <Text style={[styles.subStatVal, { color: theme.textPrimary }]}>
              ₹{Math.round(bill.mtdBill || 1184)} ({bill.mtdKwh || 142} kWh)
            </Text>
          </View>
          <View style={styles.subStatBox}>
            <Text style={[styles.subStatLabel, { color: theme.textMuted }]}>
              Daily Velocity
            </Text>
            <Text style={[styles.subStatVal, { color: theme.textPrimary }]}>
              {bill.dailyRunRateKwh || 7.5} kWh / day
            </Text>
          </View>
        </View>
      </View>

      {/* 3. Interactive Tariff Slab Progress Bar */}
      <View style={styles.slabSection}>
        <View style={styles.slabSectionHeader}>
          <View style={styles.slabTitleRow}>
            <Ionicons name="layers-outline" size={15} color={theme.accent} />
            <Text style={[styles.slabSectionTitle, { color: theme.textPrimary }]}>
              SERC Tariff Slab Tracker
            </Text>
          </View>
          <View
            style={[
              styles.activeSlabBadge,
              {
                backgroundColor:
                  currentSlabNum === 1
                    ? theme.successBg
                    : currentSlabNum === 2
                    ? theme.warningBg
                    : theme.dangerBg,
              },
            ]}
          >
            <Text
              style={[
                styles.activeSlabBadgeText,
                {
                  color:
                    currentSlabNum === 1
                      ? theme.success
                      : currentSlabNum === 2
                      ? theme.warning
                      : theme.danger,
                },
              ]}
            >
              Active: Slab {currentSlabNum} (₹
              {currentSlabNum === 1 ? '3.50' : currentSlabNum === 2 ? '5.80' : '7.90'}/unit)
            </Text>
          </View>
        </View>

        {/* Tiered Progress Bar */}
        <View style={styles.multiBarContainer}>
          <View style={[styles.barSegment, { flex: 1 }]}>
            <View
              style={[
                styles.barFill,
                {
                  width: `${slabs[0]?.percentFilled || 100}%`,
                  backgroundColor: theme.success,
                },
              ]}
            />
          </View>
          <View style={[styles.barSegment, { flex: 2 }]}>
            <View
              style={[
                styles.barFill,
                {
                  width: `${slabs[1]?.percentFilled || 62}%`,
                  backgroundColor: theme.warning,
                },
              ]}
            />
          </View>
          <View style={[styles.barSegment, { flex: 1.5 }]}>
            <View
              style={[
                styles.barFill,
                {
                  width: `${slabs[2]?.percentFilled || 0}%`,
                  backgroundColor: theme.danger,
                },
              ]}
            />
          </View>
        </View>

        {/* Slab Marker Labels */}
        <View style={styles.slabLabelsRow}>
          <View style={styles.slabLabelCol}>
            <Text style={[styles.slabRangeText, { color: theme.textPrimary }]}>
              Slab 1 (0–100)
            </Text>
            <Text style={[styles.slabRateText, { color: theme.success }]}>
              ₹3.50/unit
            </Text>
          </View>
          <View style={[styles.slabLabelCol, { alignItems: 'center' }]}>
            <Text style={[styles.slabRangeText, { color: theme.textPrimary }]}>
              Slab 2 (101–300)
            </Text>
            <Text style={[styles.slabRateText, { color: theme.warning }]}>
              ₹5.80/unit
            </Text>
          </View>
          <View style={[styles.slabLabelCol, { alignItems: 'flex-end' }]}>
            <Text style={[styles.slabRangeText, { color: theme.textPrimary }]}>
              Slab 3 (301+)
            </Text>
            <Text style={[styles.slabRateText, { color: theme.danger }]}>
              ₹7.90/unit
            </Text>
          </View>
        </View>

        {/* Proactive Slab Warning Alert */}
        <View
          style={[
            styles.slabAlertBanner,
            {
              backgroundColor: theme.accentSoft,
              borderColor: theme.accent,
            },
          ]}
        >
          <Ionicons name="information-circle" size={16} color={theme.accent} />
          <Text style={[styles.slabAlertText, { color: theme.textPrimary }]}>
            {bill.slabWarning ||
              '75 kWh remaining in Slab 2 before rate increases to ₹7.90/unit'}
          </Text>
        </View>

        {/* Expandable Progressive Cost & Fixed Charge Breakdown */}
        <TouchableOpacity
          style={styles.expandToggleRow}
          onPress={() => setShowCostDetails(!showCostDetails)}
          activeOpacity={0.7}
        >
          <Text style={[styles.expandToggleText, { color: theme.accent }]}>
            {showCostDetails ? 'Hide Detailed Charges' : 'View SERC Fixed & Duty Breakdown'}
          </Text>
          <Ionicons
            name={showCostDetails ? 'chevron-up' : 'chevron-down'}
            size={14}
            color={theme.accent}
          />
        </TouchableOpacity>

        {showCostDetails && (
          <View
            style={[
              styles.costBreakdownBox,
              { backgroundColor: theme.cardHover, borderColor: theme.cardBorder },
            ]}
          >
            <View style={styles.breakdownRow}>
              <Text style={[styles.breakdownKey, { color: theme.textSecondary }]}>
                Energy Charges (Tiered)
              </Text>
              <Text style={[styles.breakdownVal, { color: theme.textPrimary }]}>
                ₹{bill.progressiveCostDetails?.energyCharges || 1075}
              </Text>
            </View>
            <View style={styles.breakdownRow}>
              <Text style={[styles.breakdownKey, { color: theme.textSecondary }]}>
                Fixed Connection Charge (1 kW)
              </Text>
              <Text style={[styles.breakdownVal, { color: theme.textPrimary }]}>
                ₹{bill.progressiveCostDetails?.fixedCharges || 110}
              </Text>
            </View>
            <View style={styles.breakdownRow}>
              <Text style={[styles.breakdownKey, { color: theme.textSecondary }]}>
                Fuel Adjustment Charge (FAC @ ₹0.38/unit)
              </Text>
              <Text style={[styles.breakdownVal, { color: theme.textPrimary }]}>
                ₹{bill.progressiveCostDetails?.fuelAdjustmentCharges || 85.5}
              </Text>
            </View>
            <View style={styles.breakdownRow}>
              <Text style={[styles.breakdownKey, { color: theme.textSecondary }]}>
                State Electricity Duty (5%)
              </Text>
              <Text style={[styles.breakdownVal, { color: theme.textPrimary }]}>
                ₹{bill.progressiveCostDetails?.electricityDuty || 59}
              </Text>
            </View>
            {billExplain?.drivers?.length > 0 && (
              <View style={{ marginTop: 8, paddingTop: 8, borderTopWidth: 0.5, borderTopColor: theme.cardBorder }}>
                <Text style={{ fontSize: 11, fontWeight: '700', color: theme.textSecondary, marginBottom: 4 }}>
                  Why your projected bill changed
                </Text>
                {billExplain.drivers.slice(0, 3).map((d, i) => (
                  <Text key={i} style={{ fontSize: 11, color: theme.textMuted, marginBottom: 2 }}>
                    • {d.factor}: {d.detail}
                  </Text>
                ))}
              </View>
            )}
          </View>
        )}
      </View>

      {/* 4. Time-of-Day (ToD) Surcharge & Appliance Shifting Calculator */}
      <View
        style={[
          styles.todCard,
          {
            backgroundColor: theme.cardHover,
            borderColor: theme.cardBorder,
          },
        ]}
      >
        <View style={styles.todHeaderRow}>
          <View style={styles.todTitleRow}>
            <Ionicons name="time-outline" size={16} color={theme.warning} />
            <Text style={[styles.todTitle, { color: theme.textPrimary }]}>
              Time-of-Day (ToD) Peak Surcharge
            </Text>
          </View>
          <View style={[styles.todPeakChip, { backgroundColor: theme.warningBg }]}>
            <Text style={[styles.todPeakChipText, { color: theme.warning }]}>
              18:00 – 22:00 (+25%)
            </Text>
          </View>
        </View>

        <Text style={[styles.todSubtext, { color: theme.textSecondary }]}>
          Tap appliances to shift outside evening peak hours and instantly cut your bill:
        </Text>

        {/* Appliance Shifting Chips */}
        <View style={styles.applianceChipsContainer}>
          {(bill.todAnalysis?.applianceRecommendations || []).map(app => {
            const isShifted = shiftedAppliances.includes(app.id);
            return (
              <TouchableOpacity
                key={app.id}
                style={[
                  styles.applianceChip,
                  {
                    backgroundColor: isShifted ? theme.primaryLight : theme.cardBg,
                    borderColor: isShifted ? theme.primary : theme.cardBorder,
                  },
                ]}
                onPress={() => toggleAppliance(app.id)}
                activeOpacity={0.7}
              >
                <Ionicons
                  name={isShifted ? 'checkmark-circle' : 'ellipse-outline'}
                  size={15}
                  color={isShifted ? theme.primary : theme.textMuted}
                />
                <Text
                  style={[
                    styles.applianceChipText,
                    { color: isShifted ? theme.primary : theme.textPrimary },
                  ]}
                >
                  {app.name}
                </Text>
                <View
                  style={[
                    styles.savingBadge,
                    { backgroundColor: isShifted ? theme.primary : theme.successBg },
                  ]}
                >
                  <Text
                    style={[
                      styles.savingBadgeText,
                      { color: isShifted ? '#FFFFFF' : theme.success },
                    ]}
                  >
                    +₹{Math.round(app.monthly_saving_rs)}
                  </Text>
                </View>
              </TouchableOpacity>
            );
          })}
        </View>

        {/* Dynamic Savings Highlight Banner */}
        <View
          style={[
            styles.savingsBanner,
            {
              backgroundColor: theme.successBg,
              borderColor: theme.successBorder,
            },
          ]}
        >
          <View style={styles.savingsBannerLeft}>
            <Ionicons name="sparkles" size={17} color={theme.success} />
            <View>
              <Text style={[styles.savingsBannerTitle, { color: theme.success }]}>
                Potential Monthly Bachat: ₹{Math.round(applianceSavings)} / month
              </Text>
              <Text style={[styles.savingsBannerSub, { color: theme.textSecondary }]}>
                Projected bill drops from ₹{Math.round(projectedBill)} ➔ ₹{optimizedBill}
              </Text>
            </View>
          </View>
        </View>
      </View>

      {/* 5. Monthly Budget Ceiling & Velocity Alert */}
      <View style={styles.budgetSection}>
        <View style={styles.budgetHeader}>
          <Text style={[styles.budgetLabel, { color: theme.textSecondary }]}>
            Monthly Budget Target (₹{budgetCap})
          </Text>
          <Text
            style={[
              styles.budgetStatusText,
              { color: isOverBudget ? theme.danger : theme.success },
            ]}
          >
            {isOverBudget ? '⚠️ Exceeds Budget' : '✅ Within Budget'}
          </Text>
        </View>

        <View
          style={[
            styles.budgetTrack,
            { backgroundColor: theme.cardBorder },
          ]}
        >
          <View
            style={[
              styles.budgetFill,
              {
                width: `${Math.min(100, budgetRatio * 100)}%`,
                backgroundColor: isOverBudget ? theme.danger : theme.primary,
              },
            ]}
          />
        </View>

        <Text style={[styles.budgetAlertMessage, { color: theme.textSecondary }]}>
          {bill.budgetCeiling?.alertMessage ||
            `✅ Great job! Your projected bill is within your ₹${budgetCap} budget target.`}
        </Text>
      </View>

      {/* 6. Ask Assistant Action */}
      <TouchableOpacity
        style={[
          styles.actionButton,
          {
            backgroundColor: theme.primary,
          },
        ]}
        onPress={() =>
          onAskAssistant(
            `My projected electricity bill is ₹${Math.round(projectedBill)} and I am in Slab ${currentSlabNum}. How can I maximize my monthly savings under SERC tariffs?`
          )
        }
        activeOpacity={0.8}
      >
        <Ionicons name="chatbubble-ellipses-outline" size={16} color="#FFFFFF" />
        <Text style={styles.actionButtonText}>
          Ask AI How to Maximize Slab Savings
        </Text>
        <Ionicons name="arrow-forward" size={14} color="#FFFFFF" />
      </TouchableOpacity>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    borderRadius: 16,
    borderWidth: 1,
    padding: 16,
    gap: 14,
  },
  loadingBox: {
    padding: 24,
    alignItems: 'center',
    gap: 10,
  },
  loadingText: {
    fontSize: 12,
    fontWeight: '500',
  },
  headerRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  headerLeft: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    flex: 1,
  },
  badgeIcon: {
    width: 36,
    height: 36,
    borderRadius: 18,
    alignItems: 'center',
    justifyContent: 'center',
  },
  titleWithBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  cardTitle: {
    fontSize: 15,
    fontWeight: '700',
  },
  bachatBadge: {
    paddingHorizontal: 6,
    paddingVertical: 1.5,
    borderRadius: 4,
  },
  bachatBadgeText: {
    fontSize: 9,
    fontWeight: '800',
    letterSpacing: 0.5,
  },
  cardSubtitle: {
    fontSize: 11,
    marginTop: 1,
  },
  budgetPill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    paddingHorizontal: 8,
    paddingVertical: 5,
    borderRadius: 14,
    borderWidth: 1,
  },
  budgetPillText: {
    fontSize: 11,
    fontWeight: '700',
  },
  budgetPickerRow: {
    padding: 10,
    borderRadius: 10,
    borderWidth: 1,
    gap: 8,
  },
  budgetPickerLabel: {
    fontSize: 11,
    fontWeight: '600',
  },
  budgetChips: {
    flexDirection: 'row',
    gap: 8,
  },
  budgetChip: {
    flex: 1,
    paddingVertical: 6,
    borderRadius: 6,
    borderWidth: 1,
    alignItems: 'center',
  },
  budgetChipText: {
    fontSize: 11,
    fontWeight: '700',
  },
  heroBox: {
    flexDirection: 'row',
    borderRadius: 12,
    borderWidth: 1,
    padding: 12,
    justifyContent: 'space-between',
  },
  heroLeft: {
    flex: 1.2,
    gap: 4,
  },
  heroLabel: {
    fontSize: 11,
    fontWeight: '600',
    textTransform: 'uppercase',
    letterSpacing: 0.4,
  },
  heroAmountRow: {
    flexDirection: 'row',
    alignItems: 'baseline',
    gap: 2,
  },
  heroRupee: {
    fontSize: 16,
    fontWeight: '700',
  },
  heroAmount: {
    fontSize: 26,
    fontWeight: '800',
    letterSpacing: -0.5,
  },
  heroUnits: {
    fontSize: 11,
    marginLeft: 4,
    fontWeight: '500',
  },
  trendPill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 6,
    borderWidth: 1,
    alignSelf: 'flex-start',
    marginTop: 2,
  },
  trendPillText: {
    fontSize: 10,
    fontWeight: '700',
  },
  heroRight: {
    flex: 1,
    justifyContent: 'space-around',
    borderLeftWidth: StyleSheet.hairlineWidth,
    borderLeftColor: 'rgba(150, 150, 150, 0.25)',
    paddingLeft: 12,
  },
  subStatBox: {
    gap: 1,
  },
  subStatLabel: {
    fontSize: 10,
    fontWeight: '500',
  },
  subStatVal: {
    fontSize: 11,
    fontWeight: '700',
  },
  slabSection: {
    gap: 8,
  },
  slabSectionHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  slabTitleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  slabSectionTitle: {
    fontSize: 12,
    fontWeight: '700',
  },
  activeSlabBadge: {
    paddingHorizontal: 8,
    paddingVertical: 2,
    borderRadius: 6,
  },
  activeSlabBadgeText: {
    fontSize: 10,
    fontWeight: '700',
  },
  multiBarContainer: {
    flexDirection: 'row',
    height: 10,
    borderRadius: 5,
    overflow: 'hidden',
    gap: 3,
  },
  barSegment: {
    backgroundColor: 'rgba(150, 150, 150, 0.2)',
    borderRadius: 4,
    overflow: 'hidden',
  },
  barFill: {
    height: '100%',
    borderRadius: 4,
  },
  slabLabelsRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
  },
  slabLabelCol: {
    gap: 1,
  },
  slabRangeText: {
    fontSize: 10,
    fontWeight: '600',
  },
  slabRateText: {
    fontSize: 10,
    fontWeight: '700',
  },
  slabAlertBanner: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    padding: 9,
    borderRadius: 8,
    borderWidth: 1,
    marginTop: 4,
  },
  slabAlertText: {
    fontSize: 11,
    fontWeight: '600',
    flex: 1,
    lineHeight: 15,
  },
  expandToggleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 4,
    paddingVertical: 4,
  },
  expandToggleText: {
    fontSize: 11,
    fontWeight: '600',
  },
  costBreakdownBox: {
    padding: 10,
    borderRadius: 8,
    borderWidth: 1,
    gap: 6,
  },
  breakdownRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  breakdownKey: {
    fontSize: 11,
  },
  breakdownVal: {
    fontSize: 11,
    fontWeight: '700',
  },
  todCard: {
    borderRadius: 12,
    borderWidth: 1,
    padding: 12,
    gap: 10,
  },
  todHeaderRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  todTitleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  todTitle: {
    fontSize: 12,
    fontWeight: '700',
  },
  todPeakChip: {
    paddingHorizontal: 7,
    paddingVertical: 2,
    borderRadius: 4,
  },
  todPeakChipText: {
    fontSize: 10,
    fontWeight: '700',
  },
  todSubtext: {
    fontSize: 11,
    lineHeight: 15,
  },
  applianceChipsContainer: {
    gap: 6,
  },
  applianceChip: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 10,
    paddingVertical: 8,
    borderRadius: 8,
    borderWidth: 1,
  },
  applianceChipText: {
    fontSize: 12,
    fontWeight: '600',
    flex: 1,
    marginLeft: 8,
  },
  savingBadge: {
    paddingHorizontal: 6,
    paddingVertical: 2,
    borderRadius: 4,
  },
  savingBadgeText: {
    fontSize: 10,
    fontWeight: '700',
  },
  savingsBanner: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    padding: 10,
    borderRadius: 8,
    borderWidth: 1,
  },
  savingsBannerLeft: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    flex: 1,
  },
  savingsBannerTitle: {
    fontSize: 12,
    fontWeight: '700',
  },
  savingsBannerSub: {
    fontSize: 10,
    marginTop: 1,
  },
  budgetSection: {
    gap: 6,
  },
  budgetHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  budgetLabel: {
    fontSize: 11,
    fontWeight: '600',
  },
  budgetStatusText: {
    fontSize: 11,
    fontWeight: '700',
  },
  budgetTrack: {
    height: 6,
    borderRadius: 3,
    overflow: 'hidden',
  },
  budgetFill: {
    height: '100%',
    borderRadius: 3,
  },
  budgetAlertMessage: {
    fontSize: 10,
    lineHeight: 14,
  },
  actionButton: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    paddingVertical: 10,
    borderRadius: 10,
    gap: 8,
    marginTop: 2,
  },
  actionButtonText: {
    color: '#FFFFFF',
    fontSize: 12,
    fontWeight: '700',
  },
});
