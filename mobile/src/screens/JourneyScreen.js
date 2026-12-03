import React, { useEffect, useState } from 'react';
import {
  View,
  Text,
  StyleSheet,
  ScrollView,
  TouchableOpacity,
  ActivityIndicator,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useTheme } from '../theme/ThemeContext';
import { useAuth } from '../context/AuthContext';
import Header from '../components/Header';
import { getEnergyJourney, recordJourneyEvent } from '../services/api';

const DEMO_JOURNEY = {
  level: 'Smart Saver',
  xp: 140,
  next_level: 'Efficiency Champion',
  next_level_xp: 300,
  progress_pct: 20,
  current_streak: 4,
  longest_streak: 6,
  checked_in_today: false,
  weekly_calendar: [
    { date: 'Mon', day_label: 'Mon', completed: true, is_today: false },
    { date: 'Tue', day_label: 'Tue', completed: true, is_today: false },
    { date: 'Wed', day_label: 'Wed', completed: true, is_today: false },
    { date: 'Thu', day_label: 'Thu', completed: true, is_today: false },
    { date: 'Fri', day_label: 'Fri', completed: false, is_today: true },
    { date: 'Sat', day_label: 'Sat', completed: false, is_today: false },
    { date: 'Sun', day_label: 'Sun', completed: false, is_today: false },
  ],
  challenges: [
    { id: 'reduce_standby', title: 'Reduce standby consumption', description: 'Switch off idle appliances overnight.', xp: 30, completed: false },
    { id: 'understand_appliances', title: 'Understand appliance usage', description: 'Inspect your appliance breakdown.', xp: 30, completed: true },
    { id: 'review_consumption', title: 'Review consumption', description: 'Check your 24h & weekly trend.', xp: 30, completed: false },
  ],
  achievements: [
    { id: 'first_week', title: 'First Week', description: '7-day energy check-in streak', icon: 'calendar', unlocked: false },
    { id: 'bill_detective', title: 'Bill Detective', description: 'Reviewed weekly billing report', icon: 'receipt', unlocked: true },
    { id: 'peak_controller', title: 'Peak Controller', description: 'Completed verified load shift', icon: 'flash', unlocked: false },
    { id: 'anomaly_hunter', title: 'Anomaly Hunter', description: 'Investigated a spike alert', icon: 'search', unlocked: true },
    { id: 'solar_champion', title: 'Solar Champion', description: 'Engaged with solar goals', icon: 'sunny', unlocked: false },
    { id: 'consistency_king', title: 'Consistency King', description: 'Reached 300+ XP', icon: 'trophy', unlocked: false },
  ],
  recent_events: [],
};

export default function JourneyScreen({ onOpenProfile }) {
  const { theme } = useTheme();
  const { isAuthenticated, activeHouseholdId } = useAuth();
  const [journey, setJourney] = useState(null);
  const [loading, setLoading] = useState(true);
  const [feedback, setFeedback] = useState('');

  const loadJourney = async () => {
    if (!isAuthenticated) {
      setJourney(DEMO_JOURNEY);
      setLoading(false);
      return;
    }
    try {
      const data = await getEnergyJourney();
      setJourney(data);
    } catch (_err) {
      setJourney(DEMO_JOURNEY);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadJourney();
  }, [isAuthenticated]);

  const handleAction = async (eventType, metadata = null) => {
    if (!isAuthenticated) {
      setFeedback('Sign in to persist XP, streaks, and achievements.');
      return;
    }
    try {
      const res = await recordJourneyEvent({
        eventType,
        householdId: activeHouseholdId,
        metadata,
      });
      if (res.journey) setJourney(res.journey);
      setFeedback(res.duplicate ? 'Already claimed for this period!' : `+${res.xp_awarded} XP earned!`);
    } catch (err) {
      setFeedback(err.message);
    }
  };

  if (loading || !journey) {
    return (
      <View style={[styles.center, { backgroundColor: theme.bg }]}>
        <ActivityIndicator size="large" color={theme.primary} />
      </View>
    );
  }

  return (
    <View style={[styles.container, { backgroundColor: theme.bg }]}>
      <Header title="Energy Journey" subtitle="Streaks, XP & Milestones" onOpenProfile={onOpenProfile} />
      <ScrollView contentContainerStyle={styles.content}>
        {!!feedback && (
          <View style={[styles.feedbackBanner, { backgroundColor: theme.primaryLight, borderColor: theme.primaryBorder }]}>
            <Text style={{ color: theme.primary, fontWeight: '700', fontSize: 13 }}>{feedback}</Text>
          </View>
        )}

        {/* Level & XP Card */}
        <View style={[styles.card, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
          <View style={styles.rowBetween}>
            <View>
              <Text style={[styles.levelBadge, { color: theme.primary }]}>{journey.level}</Text>
              <Text style={[styles.xpText, { color: theme.textPrimary }]}>{journey.xp} XP</Text>
            </View>
            <View style={[styles.streakPill, { backgroundColor: theme.warningBg, borderColor: theme.warningBorder }]}>
              <Ionicons name="flame" size={18} color={theme.warning} />
              <Text style={{ color: theme.warning, fontWeight: '800', fontSize: 14 }}>
                {journey.current_streak}d Streak
              </Text>
            </View>
          </View>

          <View style={[styles.xpTrack, { backgroundColor: theme.inputBg }]}>
            <View style={[styles.xpFill, { backgroundColor: theme.primary, width: `${journey.progress_pct || 0}%` }]} />
          </View>
          <Text style={{ color: theme.textSecondary, fontSize: 12, marginTop: 6 }}>
            {journey.next_level ? `${journey.next_level_xp - journey.xp} XP to ${journey.next_level}` : 'Maximum Level Reached!'}
          </Text>

          {/* 7-Day Streak Calendar */}
          <View style={styles.calendarRow}>
            {(journey.weekly_calendar || []).map(day => (
              <View key={day.date} style={styles.dayCol}>
                <View
                  style={[
                    styles.dayDot,
                    {
                      backgroundColor: day.completed ? theme.primary : theme.inputBg,
                      borderColor: day.is_today ? theme.accent : theme.cardBorder,
                    },
                  ]}
                >
                  {day.completed && <Ionicons name="checkmark" size={14} color="#FFFFFF" />}
                </View>
                <Text style={{ color: day.is_today ? theme.accent : theme.textMuted, fontSize: 11, fontWeight: '600' }}>
                  {day.day_label}
                </Text>
              </View>
            ))}
          </View>

          <TouchableOpacity
            onPress={() => handleAction('daily_checkin')}
            disabled={journey.checked_in_today || journey.daily_checkin_locked}
            style={[
              styles.checkinBtn,
              {
                backgroundColor:
                  journey.checked_in_today || journey.daily_checkin_locked ? theme.inputBg : theme.primary,
                flexDirection: 'row',
                justifyContent: 'center',
                gap: 6,
              },
            ]}
          >
            {(journey.checked_in_today || journey.daily_checkin_locked) && (
              <Ionicons name="lock-closed" size={15} color={theme.textSecondary} />
            )}
            <Text
              style={{
                color:
                  journey.checked_in_today || journey.daily_checkin_locked ? theme.textSecondary : '#FFFFFF',
                fontWeight: '700',
              }}
            >
              {journey.checked_in_today || journey.daily_checkin_locked
                ? 'Checked In Today · Locked until next cycle (+10 XP)'
                : 'Daily Energy Check-In (+10 XP)'}
            </Text>
          </TouchableOpacity>
        </View>

        {/* Weekly Challenges */}
        <Text style={[styles.sectionTitle, { color: theme.textPrimary }]}>Weekly Challenges</Text>
        {(journey.challenges || []).map(ch => (
          <View key={ch.id} style={[styles.challengeCard, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
            <View style={{ flex: 1 }}>
              <Text style={{ color: theme.textPrimary, fontWeight: '700', fontSize: 14 }}>{ch.title}</Text>
              <Text style={{ color: theme.textSecondary, fontSize: 12, marginTop: 2 }}>{ch.description}</Text>
            </View>
            <TouchableOpacity
              onPress={() => handleAction('challenge_complete', { challenge_id: ch.id })}
              disabled={ch.completed}
              style={[
                styles.xpChip,
                { backgroundColor: ch.completed ? theme.successBg : theme.accentSoft },
              ]}
            >
              <Text style={{ color: ch.completed ? theme.success : theme.accent, fontWeight: '700', fontSize: 12 }}>
                {ch.completed ? 'Done' : `+${ch.xp} XP`}
              </Text>
            </TouchableOpacity>
          </View>
        ))}

        {/* Achievements */}
        <Text style={[styles.sectionTitle, { color: theme.textPrimary, marginTop: 10 }]}>Achievements</Text>
        <View style={styles.achGrid}>
          {(journey.achievements || []).map(ach => (
            <View
              key={ach.id}
              style={[
                styles.achCard,
                {
                  backgroundColor: theme.cardBg,
                  borderColor: ach.unlocked ? theme.primaryBorder : theme.cardBorder,
                  opacity: ach.unlocked ? 1 : 0.6,
                },
              ]}
            >
              <Ionicons name={ach.icon || 'ribbon'} size={22} color={ach.unlocked ? theme.primary : theme.textMuted} />
              <Text style={{ color: theme.textPrimary, fontWeight: '700', fontSize: 13, marginTop: 6 }}>{ach.title}</Text>
              <Text style={{ color: theme.textSecondary, fontSize: 11, marginTop: 2 }}>{ach.description}</Text>
            </View>
          ))}
        </View>
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  container: { flex: 1 },
  center: { flex: 1, justifyContent: 'center', alignItems: 'center' },
  content: { padding: 16, paddingBottom: 32 },
  feedbackBanner: { padding: 10, borderRadius: 10, borderWidth: 1, marginBottom: 12 },
  card: { borderRadius: 14, borderWidth: 1, padding: 16, marginBottom: 16 },
  rowBetween: { flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center' },
  levelBadge: { fontSize: 12, fontWeight: '800', textTransform: 'uppercase' },
  xpText: { fontSize: 26, fontWeight: '800', marginTop: 2 },
  streakPill: { flexDirection: 'row', alignItems: 'center', gap: 6, paddingHorizontal: 12, paddingVertical: 6, borderRadius: 20, borderWidth: 1 },
  xpTrack: { height: 8, borderRadius: 6, overflow: 'hidden', marginTop: 14 },
  xpFill: { height: 8, borderRadius: 6 },
  calendarRow: { flexDirection: 'row', justifyContent: 'space-between', marginTop: 16 },
  dayCol: { alignItems: 'center', gap: 4 },
  dayDot: { width: 28, height: 28, borderRadius: 14, borderWidth: 1.5, alignItems: 'center', justifyContent: 'center' },
  checkinBtn: { marginTop: 16, borderRadius: 10, paddingVertical: 12, alignItems: 'center' },
  sectionTitle: { fontSize: 16, fontWeight: '800', marginBottom: 10 },
  challengeCard: { flexDirection: 'row', alignItems: 'center', gap: 12, borderRadius: 12, borderWidth: 1, padding: 14, marginBottom: 10 },
  xpChip: { paddingHorizontal: 12, paddingVertical: 7, borderRadius: 10 },
  achGrid: { flexDirection: 'row', flexWrap: 'wrap', gap: 10 },
  achCard: { width: '48%', borderRadius: 12, borderWidth: 1, padding: 12 },
});
