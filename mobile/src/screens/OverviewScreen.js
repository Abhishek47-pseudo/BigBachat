import React, { useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  RefreshControl,
  TouchableOpacity,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useTheme } from '../theme/ThemeContext';
import Header from '../components/Header';
import SystemBanners from '../components/SystemBanners';
import MetricCard from '../components/MetricCard';
import SparklineChart from '../components/SparklineChart';
import BillEstimatorCard from '../components/BillEstimatorCard';
import EcoGamificationCard from '../components/EcoGamificationCard';
import { OverviewSkeleton } from '../components/SkeletonLoader';
import { KPI_DATA, SPARKLINE_24H, RECENT_ALERTS } from '../data/mockData';

export default function OverviewScreen({ onNavigateToTab, onOpenAnomalyDetail, onAskAssistant }) {
  const { theme, isLoadingSkeleton } = useTheme();
  const [refreshing, setRefreshing] = useState(false);
  const [lastUpdated, setLastUpdated] = useState('Updated 2 min ago');

  const onRefresh = () => {
    setRefreshing(true);
    setTimeout(() => {
      setRefreshing(false);
      setLastUpdated('Updated just now');
    }, 900);
  };

  return (
    <View style={[styles.container, { backgroundColor: theme.bg }]}>
      <Header
        title="BigBachat"
        lastUpdated={lastUpdated}
        showStatus={true}
      />
      <SystemBanners onRefresh={onRefresh} />

      {isLoadingSkeleton ? (
        <OverviewSkeleton />
      ) : (
        <ScrollView
          style={styles.scrollArea}
          contentContainerStyle={styles.scrollContent}
          showsVerticalScrollIndicator={false}
          refreshControl={
            <RefreshControl
              refreshing={refreshing}
              onRefresh={onRefresh}
              tintColor={theme.primary}
              colors={[theme.primary]}
            />
          }
        >
          {/* Section: Operational KPI Grid (2 x 2) */}
          <View style={styles.sectionHeaderRow}>
            <Text style={[styles.sectionTitle, { color: theme.textSecondary }]}>
              LIVE COMMUNITY POWER & SAVINGS
            </Text>
            <View style={styles.liveBadge}>
              <View style={[styles.pulseDot, { backgroundColor: theme.success }]} />
              <Text style={[styles.liveBadgeText, { color: theme.success }]}>Live Eco-Tracker</Text>
            </View>
          </View>

          <View style={styles.kpiGrid}>
            <View style={styles.kpiRow}>
              {/* 1. Current Demand */}
              <MetricCard
                title="Power Used Now"
                value={KPI_DATA.currentDemand}
                unit="MW"
                deviation={`▲ +${KPI_DATA.deviationPercent}% vs normal`}
                deviationType="warning"
                subText="Current electricity flow"
                style={{ flex: 1 }}
              />

              {/* 2. Expected Demand */}
              <MetricCard
                title="Normal Eco-Target"
                value={KPI_DATA.expectedDemand}
                unit="MW"
                subText="Ideal green baseline"
                subIcon="leaf-outline"
                style={{ flex: 1 }}
              />
            </View>

            <View style={styles.kpiRow}>
              {/* 3. Peak Demand Today */}
              <MetricCard
                title="Peak Rush Today"
                value={KPI_DATA.peakDemandToday}
                unit="MW"
                subText={`Highest draw at ${KPI_DATA.peakDemandTime}`}
                subIcon="time-outline"
                subColor={theme.accent}
                style={{ flex: 1 }}
              />

              {/* 4. Anomalies Today */}
              <MetricCard
                title="Unusual Spikes"
                value={KPI_DATA.anomaliesToday}
                unit=""
                subText="2 Costly surges detected"
                subIcon="alert-circle"
                subColor={theme.danger}
                style={{ flex: 1 }}
              />
            </View>
          </View>

          {/* Section: Module 1 - Bachat Engine Bill Predictor & Slab Tracker */}
          <BillEstimatorCard
            meterId="MTR-001"
            onAskAssistant={onAskAssistant}
          />

          {/* Section: Module 6 - Eco-Gamification & Carbon Offset Tracker */}
          <EcoGamificationCard
            meterId="MTR-001"
            onAskAssistant={onAskAssistant}
          />

          {/* Section: 24-Hour Sparkline Card */}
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
                  24-Hour Power Usage vs. Green Target
                </Text>
                <Text style={[styles.cardSubtitle, { color: theme.textMuted }]}>
                  Tap along the curve to see peak hours &amp; bill-saving windows
                </Text>
              </View>
              <TouchableOpacity
                onPress={() => onNavigateToTab('forecast')}
                style={styles.cardActionBtn}
              >
                <Text style={[styles.cardActionText, { color: theme.accent }]}>Outlook</Text>
                <Ionicons name="chevron-forward" size={14} color={theme.accent} />
              </TouchableOpacity>
            </View>

            <SparklineChart data={SPARKLINE_24H} height={140} />
          </View>

          {/* Section: Recent Alerts */}
          <View style={styles.sectionHeaderRow}>
            <Text style={[styles.sectionTitle, { color: theme.textSecondary }]}>
              ENERGY &amp; BILL SAVINGS ALERTS
            </Text>
            <TouchableOpacity onPress={() => onNavigateToTab('anomalies')}>
              <Text style={[styles.viewAllText, { color: theme.accent }]}>View all (4)</Text>
            </TouchableOpacity>
          </View>

          <View style={styles.alertsContainer}>
            {RECENT_ALERTS.map(alert => {
              const isHigh = alert.severity === 'High';
              return (
                <TouchableOpacity
                  key={alert.id}
                  style={[
                    styles.alertCard,
                    {
                      backgroundColor: theme.cardBg,
                      borderColor: theme.cardBorder,
                    },
                  ]}
                  onPress={() => onOpenAnomalyDetail(alert.anomalyId)}
                  activeOpacity={0.7}
                >
                  <View style={styles.alertLeft}>
                    <View
                      style={[
                        styles.severityDot,
                        { backgroundColor: isHigh ? theme.danger : theme.warning },
                      ]}
                    />
                    <View style={styles.alertContent}>
                      <View style={styles.alertTimeRow}>
                        <Text style={[styles.alertTime, { color: theme.textSecondary }]}>
                          {alert.time}
                        </Text>
                        <View
                          style={[
                            styles.severityChip,
                            {
                              backgroundColor: isHigh ? theme.dangerBg : theme.warningBg,
                              borderColor: isHigh ? theme.dangerBorder : theme.warningBorder,
                            },
                          ]}
                        >
                          <Text
                            style={[
                              styles.severityChipText,
                              { color: isHigh ? theme.danger : theme.warning },
                            ]}
                          >
                            {alert.severity}
                          </Text>
                        </View>
                      </View>
                      <Text style={[styles.alertDesc, { color: theme.textPrimary }]}>
                        {alert.description}
                      </Text>
                    </View>
                  </View>
                  <Ionicons name="chevron-forward" size={16} color={theme.textMuted} />
                </TouchableOpacity>
              );
            })}
          </View>

          {/* Prominent Callout Card at Bottom: Ask Why Demand Changed */}
          <TouchableOpacity
            style={[
              styles.askAssistantCard,
              {
                backgroundColor: theme.cardBgElevated,
                borderColor: theme.primaryBorder,
              },
            ]}
            onPress={() => onAskAssistant('Why was electricity demand so high today, and how can I save on my bill?')}
            activeOpacity={0.8}
          >
            <View style={styles.askContent}>
              <View style={[styles.askIconCircle, { backgroundColor: theme.primaryLight }]}>
                <Ionicons name="sparkles" size={20} color={theme.primary} />
              </View>
              <View style={styles.askTexts}>
                <Text style={[styles.askTitle, { color: theme.textPrimary }]}>
                  Ask BigBachat AI: How to Save Money &amp; Power
                </Text>
                <Text style={[styles.askSubtitle, { color: theme.textSecondary }]}>
                  "How can I lower my electricity bill today?" · Pocket &amp; planet tips
                </Text>
              </View>
            </View>
            <View style={[styles.askButton, { backgroundColor: theme.primary }]}>
              <Ionicons name="arrow-forward" size={18} color="#FFFFFF" />
            </View>
          </TouchableOpacity>
        </ScrollView>
      )}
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
  sectionHeaderRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    paddingHorizontal: 2,
    marginTop: 4,
  },
  sectionTitle: {
    fontSize: 11,
    fontWeight: '700',
    letterSpacing: 0.6,
  },
  liveBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 5,
  },
  pulseDot: {
    width: 6,
    height: 6,
    borderRadius: 3,
  },
  liveBadgeText: {
    fontSize: 11,
    fontWeight: '700',
  },
  kpiGrid: {
    gap: 10,
  },
  kpiRow: {
    flexDirection: 'row',
    gap: 10,
  },
  card: {
    borderRadius: 14,
    borderWidth: 1,
    padding: 16,
  },
  cardHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'flex-start',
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
  cardActionBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 2,
  },
  cardActionText: {
    fontSize: 12,
    fontWeight: '700',
  },
  viewAllText: {
    fontSize: 12,
    fontWeight: '600',
  },
  alertsContainer: {
    gap: 8,
  },
  alertCard: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    padding: 12,
    borderRadius: 12,
    borderWidth: 1,
  },
  alertLeft: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    flex: 1,
  },
  severityDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
  },
  alertContent: {
    flex: 1,
    gap: 3,
  },
  alertTimeRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  alertTime: {
    fontSize: 11,
    fontFamily: 'monospace',
  },
  severityChip: {
    paddingHorizontal: 6,
    paddingVertical: 1,
    borderRadius: 4,
    borderWidth: 1,
  },
  severityChipText: {
    fontSize: 10,
    fontWeight: '700',
  },
  alertDesc: {
    fontSize: 12,
    fontWeight: '500',
    lineHeight: 16,
  },
  askAssistantCard: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    padding: 16,
    borderRadius: 14,
    borderWidth: 1.5,
    marginTop: 6,
  },
  askContent: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 12,
    flex: 1,
  },
  askIconCircle: {
    width: 40,
    height: 40,
    borderRadius: 20,
    alignItems: 'center',
    justifyContent: 'center',
  },
  askTexts: {
    flex: 1,
  },
  askTitle: {
    fontSize: 14,
    fontWeight: '700',
  },
  askSubtitle: {
    fontSize: 11,
    marginTop: 2,
    lineHeight: 15,
  },
  askButton: {
    width: 36,
    height: 36,
    borderRadius: 18,
    alignItems: 'center',
    justifyContent: 'center',
  },
});
