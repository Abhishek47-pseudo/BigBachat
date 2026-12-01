import React, { useEffect, useState } from 'react';
import { ActivityIndicator, StyleSheet, Text, TouchableOpacity, View } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useTheme } from '../theme/ThemeContext';
import {
  getApplianceDisaggregation,
  getHouseholdProfile,
  getPersonalisedRecommendations,
  simulateOptimisedSchedule,
} from '../services/api';

export default function PersonalisationCard({ householdId = 'HH-001' }) {
  const { theme } = useTheme();
  const [loading, setLoading] = useState(true);
  const [profile, setProfile] = useState(null);
  const [nilm, setNilm] = useState(null);
  const [recs, setRecs] = useState([]);
  const [optimising, setOptimising] = useState(false);
  const [optResult, setOptResult] = useState(null);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      try {
        const [pRes, nRes, rRes] = await Promise.allSettled([
          getHouseholdProfile(householdId),
          getApplianceDisaggregation(householdId),
          getPersonalisedRecommendations(householdId),
        ]);
        if (!active) return;
        if (pRes.status === 'fulfilled' && pRes.value) setProfile(pRes.value);
        if (nRes.status === 'fulfilled' && nRes.value) setNilm(nRes.value);
        if (rRes.status === 'fulfilled' && rRes.value?.recommendations) {
          setRecs(rRes.value.recommendations);
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    load();
    return () => { active = false; };
  }, [householdId]);

  const handleRunOptimisation = async () => {
    setOptimising(true);
    try {
      const res = await simulateOptimisedSchedule({
        household_id: householdId,
        max_household_peak_kw: 5.0,
        authorize_automation: false,
      });
      setOptResult(res);
    } catch (err) {
      console.warn('[PersonalisationCard] optimisation failed:', err);
    } finally {
      setOptimising(false);
    }
  };

  if (loading && !profile && !nilm && recs.length === 0) {
    return (
      <View style={[styles.card, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
        <ActivityIndicator size="small" color={theme.primary} />
      </View>
    );
  }

  return (
    <View style={[styles.card, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
      <View style={styles.headerRow}>
        <View style={{ flex: 1 }}>
          <Text style={[styles.title, { color: theme.textPrimary }]}>
            Personalised Savings &amp; Schedule
          </Text>
          <Text style={[styles.subtitle, { color: theme.textMuted }]}>
            {profile?.archetype ? `${profile.archetype.replace(/_/g, ' ')} · Target ${profile.targets?.monthly_kwh_target ?? 300} kWh/mo` : 'Tailored household energy plan (kWh)'}
          </Text>
        </View>
        <View style={[styles.badge, { backgroundColor: theme.primaryLight }]}>
          <Text style={[styles.badgeText, { color: theme.primary }]}>ADVISORY</Text>
        </View>
      </View>

      {/* NILM Inferred Appliance Breakdown */}
      {nilm?.appliances?.length > 0 && (
        <View style={[styles.section, { borderTopColor: theme.cardBorder }]}>
          <Text style={[styles.sectionTitle, { color: theme.textSecondary }]}>
            Estimated Appliance Usage (Inferred kWh/day)
          </Text>
          {nilm.appliances.slice(0, 4).map((app, idx) => (
            <View key={`${app.name}-${idx}`} style={styles.row}>
              <Text style={[styles.rowLabel, { color: theme.textPrimary }]}>{app.name}</Text>
              <Text style={[styles.rowValue, { color: theme.textSecondary }]}>
                {app.estimated_daily_kwh} kWh ({app.confidence_low_kwh}–{app.confidence_high_kwh})
              </Text>
            </View>
          ))}
          <Text style={[styles.disclaimer, { color: theme.textMuted }]}>
            Estimated via NILM disaggregation — not direct sub-meter telemetry.
          </Text>
        </View>
      )}

      {/* Top Recommendations */}
      {recs.length > 0 && (
        <View style={[styles.section, { borderTopColor: theme.cardBorder }]}>
          <Text style={[styles.sectionTitle, { color: theme.textSecondary }]}>
            Top Energy Recommendations
          </Text>
          {recs.slice(0, 2).map((rec, idx) => (
            <View key={rec.recommendation_id || idx} style={[styles.recBox, { backgroundColor: theme.cardHover }]}>
              <Text style={[styles.recTitle, { color: theme.textPrimary }]}>{rec.title}</Text>
              <Text style={[styles.recMeta, { color: theme.success }]}>
                Est. save {rec.estimated_monthly_savings_kwh ?? rec.estimated_kwh_saved ?? 0} kWh/mo (₹{rec.estimated_monthly_savings_inr ?? rec.estimated_inr_saved ?? 0})
              </Text>
            </View>
          ))}
        </View>
      )}

      {/* Constrained Schedule Optimisation */}
      <TouchableOpacity
        style={[styles.optBtn, { backgroundColor: theme.primary }]}
        onPress={handleRunOptimisation}
        disabled={optimising}
        activeOpacity={0.8}
      >
        <Ionicons name="options-outline" size={16} color="#FFFFFF" />
        <Text style={styles.optBtnText}>
          {optimising ? 'Simulating Schedule...' : 'Simulate Optimised Appliance Schedule'}
        </Text>
      </TouchableOpacity>

      {optResult && (
        <View style={[styles.optResultBox, { backgroundColor: theme.cardHover, borderColor: theme.cardBorder }]}>
          <Text style={[styles.optResultTitle, { color: theme.textPrimary }]}>
            Simulated Daily Cost: ₹{optResult.optimised_daily_cost_inr} (vs ₹{optResult.baseline_daily_cost_inr} baseline)
          </Text>
          <Text style={[styles.optResultSub, { color: theme.textSecondary }]}>
            Solver: {optResult.solver_status} · Peak capped at {optResult.peak_demand_after_kw} kW · Automation: manual approval required
          </Text>
        </View>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    borderRadius: 14,
    borderWidth: 1,
    padding: 16,
    marginBottom: 14,
  },
  headerRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 10,
  },
  title: {
    fontSize: 15,
    fontWeight: '700',
  },
  subtitle: {
    fontSize: 12,
    marginTop: 2,
    textTransform: 'capitalize',
  },
  badge: {
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 999,
  },
  badgeText: {
    fontSize: 10,
    fontWeight: '700',
  },
  section: {
    borderTopWidth: 0.5,
    paddingTop: 10,
    marginTop: 8,
  },
  sectionTitle: {
    fontSize: 11,
    fontWeight: '700',
    marginBottom: 6,
    textTransform: 'uppercase',
  },
  row: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    paddingVertical: 3,
  },
  rowLabel: {
    fontSize: 12,
    fontWeight: '600',
  },
  rowValue: {
    fontSize: 12,
  },
  disclaimer: {
    fontSize: 10,
    marginTop: 4,
    fontStyle: 'italic',
  },
  recBox: {
    borderRadius: 8,
    padding: 8,
    marginBottom: 6,
  },
  recTitle: {
    fontSize: 12,
    fontWeight: '600',
  },
  recMeta: {
    fontSize: 11,
    fontWeight: '700',
    marginTop: 2,
  },
  optBtn: {
    marginTop: 10,
    borderRadius: 10,
    paddingVertical: 10,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
  },
  optBtnText: {
    color: '#FFFFFF',
    fontSize: 12,
    fontWeight: '700',
  },
  optResultBox: {
    marginTop: 10,
    padding: 10,
    borderRadius: 8,
    borderWidth: 1,
  },
  optResultTitle: {
    fontSize: 12,
    fontWeight: '700',
  },
  optResultSub: {
    fontSize: 11,
    marginTop: 2,
  },
});
