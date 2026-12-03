import React from 'react';
import { Modal, View, Text, TouchableOpacity, StyleSheet, ScrollView } from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useTheme } from '../theme/ThemeContext';

const DEFAULT_EXPLANATIONS = {
  consumption: {
    title: 'Current Consumption',
    represents: 'Live and recent electricity usage measured in kilowatt-hours (kWh) for your active household.',
    changed: 'Usage fluctuates with high-draw appliances such as air conditioners, geysers, and cooking loads.',
    whyItMatters: 'Tracking consumption against your baseline helps catch unexpected spikes before your monthly bill arrives.',
    action: 'Shift heavy appliances outside 18:00–22:00 peak hours and keep AC setpoints at 24°C–25°C.',
  },
  forecast: {
    title: 'Demand Forecast',
    represents: 'Projected electricity demand over the next 24h, 48h, or 7 days with a 90% confidence band.',
    changed: 'Forecasts adjust dynamically for time-of-day patterns, day-of-week habits, and weather.',
    whyItMatters: 'Knowing upcoming peak windows lets you plan appliance schedules and avoid higher tariff slabs.',
    action: 'Use the Outlook tab to pre-cool rooms or run laundry during lower-demand daytime hours.',
  },
  anomalies: {
    title: 'Spike & Anomaly Alerts',
    represents: 'Unusual consumption deviations flagged when usage diverges significantly from your expected pattern.',
    changed: 'Recent spikes indicate either a high-draw appliance running longer than usual or abnormal standby load.',
    whyItMatters: 'Unchecked anomalies can inflate your bill or signal faulty wiring/appliance efficiency loss.',
    action: 'Inspect the Spike Alerts tab and tap "Investigate" to earn +15 XP and check root causes.',
  },
  appliances: {
    title: 'Appliance Breakdown (Inferred)',
    represents: 'Estimated share of electricity used by cooling, water heating, refrigeration, and standby loads.',
    changed: 'Estimates are inferred from total meter load curves and carry explicit uncertainty bounds.',
    whyItMatters: 'Identifying top energy consumers helps you focus savings where they have the biggest impact.',
    action: 'Check standby loads at night and review personalised appliance recommendations.',
  },
  billing: {
    title: 'Monthly Bill Estimate',
    represents: 'Projected month-end electricity bill in ₹ based on your run-rate and SERC domestic tariff slabs.',
    changed: 'Crossing higher kWh slabs increases the per-unit rate, accelerating bill growth.',
    whyItMatters: 'Staying below the next tariff slab boundary can save significantly on your monthly bill.',
    action: 'Review your monthly kWh budget in Profile & Settings and simulate appliance shifts.',
  },
  tariff: {
    title: 'Tariffs & Time-of-Day (ToD)',
    represents: 'Slab-based energy rates plus fixed charges, fuel adjustment charges (FAC), and ToD surcharges.',
    changed: 'Evening peak hours (18:00–22:00) carry higher effective grid cost under ToD structures.',
    whyItMatters: 'Using the same kWh during off-peak hours costs less and reduces grid stress.',
    action: 'Run washing machines, dishwashers, or EV/battery charging during off-peak or solar hours.',
  },
  optimisation: {
    title: 'Schedule Optimisation',
    represents: 'Constrained appliance scheduling and solar/battery dispatch suggestions tailored to your home.',
    changed: 'Recommendations separate estimated savings from verified post-action savings.',
    whyItMatters: 'Small daily schedule shifts compound into meaningful monthly ₹ and CO2 reductions.',
    action: 'Accept a recommendation in Insights and log completion to verify your real savings (+40 XP).',
  },
};

export default function ExplainThisModal({ visible, topic = 'consumption', customData = null, onClose }) {
  const { theme } = useTheme();
  const base = DEFAULT_EXPLANATIONS[topic] || DEFAULT_EXPLANATIONS.consumption;
  const info = customData ? { ...base, ...customData } : base;

  const sections = [
    { icon: 'analytics-outline', label: '1. What This Metric Represents', text: info.represents },
    { icon: 'trending-up-outline', label: '2. What Changed', text: info.changed },
    { icon: 'bulb-outline', label: '3. Why It Matters', text: info.whyItMatters },
    { icon: 'checkmark-circle-outline', label: '4. What You Can Do', text: info.action },
  ];

  return (
    <Modal visible={visible} transparent animationType="fade" onRequestClose={onClose}>
      <View style={[styles.overlay, { backgroundColor: theme.modalOverlay }]}>
        <View style={[styles.sheet, { backgroundColor: theme.cardBgElevated, borderColor: theme.cardBorder }]}>
          <View style={styles.header}>
            <View style={styles.titleRow}>
              <Ionicons name="help-circle" size={22} color={theme.primary} />
              <Text style={[styles.title, { color: theme.textPrimary }]}>{info.title}</Text>
            </View>
            <TouchableOpacity onPress={onClose} accessibilityLabel="Close explanation">
              <Ionicons name="close" size={22} color={theme.textSecondary} />
            </TouchableOpacity>
          </View>

          <ScrollView style={styles.body}>
            {sections.map(sec => (
              <View key={sec.label} style={[styles.secCard, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
                <View style={styles.secHeader}>
                  <Ionicons name={sec.icon} size={16} color={theme.accent} />
                  <Text style={[styles.secTitle, { color: theme.textPrimary }]}>{sec.label}</Text>
                </View>
                <Text style={[styles.secText, { color: theme.textSecondary }]}>{sec.text}</Text>
              </View>
            ))}
          </ScrollView>

          <TouchableOpacity onPress={onClose} style={[styles.doneBtn, { backgroundColor: theme.primary }]}>
            <Text style={styles.doneText}>Got It</Text>
          </TouchableOpacity>
        </View>
      </View>
    </Modal>
  );
}

const styles = StyleSheet.create({
  overlay: { flex: 1, justifyContent: 'center', padding: 18 },
  sheet: { borderRadius: 16, borderWidth: 1, padding: 18, maxHeight: '82%', maxWidth: 520, width: '100%', alignSelf: 'center' },
  header: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 },
  titleRow: { flexDirection: 'row', alignItems: 'center', gap: 8, flex: 1 },
  title: { fontSize: 18, fontWeight: '800' },
  body: { marginBottom: 12 },
  secCard: { borderRadius: 12, borderWidth: 1, padding: 12, marginBottom: 10 },
  secHeader: { flexDirection: 'row', alignItems: 'center', gap: 6, marginBottom: 4 },
  secTitle: { fontSize: 13, fontWeight: '700' },
  secText: { fontSize: 13, lineHeight: 19 },
  doneBtn: { borderRadius: 10, paddingVertical: 12, alignItems: 'center' },
  doneText: { color: '#FFFFFF', fontWeight: '700', fontSize: 14 },
});
