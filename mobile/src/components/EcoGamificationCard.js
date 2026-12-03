import React, { useState, useEffect, useRef } from 'react';
import {
  View,
  Text,
  StyleSheet,
  TouchableOpacity,
  ActivityIndicator,
  Modal,
  Animated,
} from 'react-native';
import { Ionicons } from '@expo/vector-icons';
import { useTheme } from '../theme/ThemeContext';
import {
  getEcoGamificationDashboard,
  logEcoAction,
} from '../services/api';

export default function EcoGamificationCard({
  meterId = 'MTR-001',
  householdId = 'HH-001',
  onAskAssistant,
}) {
  const { theme } = useTheme();
  const [loading, setLoading] = useState(true);
  const [data, setData] = useState(null);
  const [activeTab, setActiveTab] = useState('carbon'); // 'carbon' | 'badges' | 'rank'
  const [selectedBadge, setSelectedBadge] = useState(null);
  const [actionSuccessMsg, setActionSuccessMsg] = useState(null);
  const [completedNotif, setCompletedNotif] = useState(null);
  const [loggingAction, setLoggingAction] = useState(false);
  const verifiedPulse = useRef(new Animated.Value(1)).current;
  const prevVerifiedSetRef = useRef(new Set());

  const triggerVerifiedAnimation = () => {
    verifiedPulse.setValue(0.92);
    Animated.spring(verifiedPulse, {
      toValue: 1,
      friction: 4,
      tension: 120,
      useNativeDriver: true,
    }).start();
  };

  // Fetch gamification profile (silently on background refreshes)
  const fetchDashboard = async (silent = false) => {
    try {
      if (!silent) setLoading(true);
      const res = await getEcoGamificationDashboard(meterId, householdId);
      setData(res);

      const newlyCompleted = Array.isArray(res?.newlyCompletedQuests)
        ? res.newlyCompletedQuests
        : [];
      const currentVerified = new Set(
        (res?.quests || [])
          .filter(q => q.validation_status === 'VERIFIED')
          .map(q => q.quest_id)
      );

      let notifPayload = null;
      if (newlyCompleted.length > 0) {
        const first = newlyCompleted[0];
        notifPayload = {
          title: `Quest Completed: ${first.title}`,
          message:
            newlyCompleted.length > 1
              ? `${newlyCompleted.length} quests auto-completed from your live energy savings!`
              : first.message,
        };
      } else if (prevVerifiedSetRef.current.size > 0) {
        const newlySeen = (res?.quests || []).find(
          q =>
            q.validation_status === 'VERIFIED' &&
            !prevVerifiedSetRef.current.has(q.quest_id)
        );
        if (newlySeen) {
          notifPayload = {
            title: `Quest Completed: ${newlySeen.title}`,
            message: `+${newlySeen.reward_points} XP & ${newlySeen.reward_co2_kg} kg CO₂ auto-awarded!`,
          };
        }
      }

      prevVerifiedSetRef.current = currentVerified;

      if (notifPayload) {
        triggerVerifiedAnimation();
        setCompletedNotif(notifPayload);
        setTimeout(() => {
          setCompletedNotif(null);
        }, 8000);
      }
    } catch (err) {
      console.warn('Failed to load gamification dashboard:', err);
    } finally {
      if (!silent) setLoading(false);
    }
  };

  useEffect(() => {
    fetchDashboard(false);
    const interval = setInterval(() => {
      fetchDashboard(true);
    }, 15000);
    return () => clearInterval(interval);
  }, [meterId, householdId]);

  // Handle logging an action (submits PENDING claim — never instant-awards points)
  const handleLogAction = async actionId => {
    if (loggingAction) return;
    try {
      setLoggingAction(true);
      const res = await logEcoAction(meterId, actionId, null, householdId);
      setActionSuccessMsg(res.congratulationsMessage);
      await fetchDashboard(true);
      setTimeout(() => {
        setActionSuccessMsg(null);
      }, 4500);
    } catch (err) {
      console.warn('Failed to log eco action:', err);
    } finally {
      setLoggingAction(false);
    }
  };

  if (loading && !data) {
    return (
      <View style={[styles.card, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
        <View style={styles.loadingContainer}>
          <ActivityIndicator size="small" color={theme.primary} />
          <Text style={[styles.loadingText, { color: theme.textSecondary }]}>
            Calculating Carbon Offset &amp; Eco-Streaks...
          </Text>
        </View>
      </View>
    );
  }

  const profile = data?.userProfile || {
    currentStreakDays: 6,
    totalEcoPoints: 1420,
    currentLevel: 3,
    levelTitle: 'Green Luminary',
    pointsInCurrentLevel: 420,
    nextLevelPoints: 500,
    levelProgressPercent: 84.0,
    unlockedBadgesCount: 4,
    totalBadgesCount: 6,
  };

  const carbon = data?.carbonMetrics || {
    consumedKwh: 215.0,
    baselineKwh: 262.5,
    unitsSavedKwh: 47.5,
    co2AvoidedKg: 38.95,
    treesDisplayCount: 4,
    relatableStatement: 'Equivalent to planting 4 mature trees this month',
    evKmEquivalent: 332.5,
    smartphonesCharged: 4750,
  };

  const badges = data?.badges || [];
  const neighborhood = data?.neighborhood || {
    locality: 'Mathura West',
    userProjectedKwh: 215.0,
    neighborhoodAverageKwh: 262.5,
    ecoLeaderTop10Kwh: 175.0,
    differencePercent: 18.1,
    comparisonStatement: 'You used 18% less electricity than similar homes in Mathura West',
    percentileBadge: 'Top 14% in Mathura West',
    distribution: [],
  };

  const streakHistory = data?.streakHistory || [];
  const dailyQuest = data?.dailyQuest;
  const actionOptions = data?.actionOptions || [];

  return (
    <View style={[styles.card, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
      {/* 1. Header with Streak and Level Progress */}
      <View style={styles.headerRow}>
        <View style={styles.headerLeft}>
          <View style={styles.titleRow}>
            <Text style={[styles.badgeIconLarge]}>🌱</Text>
            <View>
              <Text style={[styles.cardTitle, { color: theme.textPrimary }]}>
                Eco-Gamification &amp; Carbon Offset
              </Text>
              <Text style={[styles.cardSubtitle, { color: theme.textMuted }]}>
                Module 6 · CEA 0.82 kg CO₂/kWh Standard
              </Text>
            </View>
          </View>
        </View>

        {/* Animated Streak Fire Badge */}
        <View style={[styles.streakPill, { backgroundColor: '#FFEDD5', borderColor: '#FDBA74' }]}>
          <Text style={styles.fireEmoji}>🔥</Text>
          <Text style={[styles.streakPillText, { color: '#C2410C' }]}>
            {profile.currentStreakDays}d Streak
          </Text>
        </View>
      </View>

      {/* 2. Level Bar & XP Progress */}
      <View style={[styles.levelBanner, { backgroundColor: theme.cardBgElevated, borderColor: theme.cardBorder }]}>
        <View style={styles.levelInfoRow}>
          <View style={styles.levelTitleWrap}>
            <View style={[styles.levelNumberBadge, { backgroundColor: theme.primary }]}>
              <Text style={styles.levelNumberText}>Lvl {profile.currentLevel}</Text>
            </View>
            <Text style={[styles.levelNameText, { color: theme.textPrimary }]}>
              {profile.levelTitle}
            </Text>
          </View>
          <Text style={[styles.xpText, { color: theme.textSecondary }]}>
            {profile.pointsInCurrentLevel} / {profile.nextLevelPoints} XP ({profile.totalEcoPoints} pts)
          </Text>
        </View>

        {/* Progress bar */}
        <View style={[styles.progressBarTrack, { backgroundColor: theme.chartGrid || '#1E293B' }]}>
          <View
            style={[
              styles.progressBarFill,
              { width: `${Math.min(100, profile.levelProgressPercent)}%`, backgroundColor: theme.primary },
            ]}
          />
        </View>
      </View>

      {/* 3. Subtabs Switcher */}
      <View style={[styles.tabsRow, { borderBottomColor: theme.cardBorder }]}>
        <TouchableOpacity
          style={[
            styles.tabBtn,
            activeTab === 'carbon' && [styles.tabBtnActive, { borderBottomColor: theme.success }],
          ]}
          onPress={() => setActiveTab('carbon')}
          activeOpacity={0.7}
        >
          <Ionicons
            name="leaf-outline"
            size={16}
            color={activeTab === 'carbon' ? theme.success : theme.textSecondary}
          />
          <Text
            style={[
              styles.tabBtnText,
              { color: activeTab === 'carbon' ? theme.success : theme.textSecondary },
            ]}
          >
            Carbon &amp; Trees
          </Text>
        </TouchableOpacity>

        <TouchableOpacity
          style={[
            styles.tabBtn,
            activeTab === 'badges' && [styles.tabBtnActive, { borderBottomColor: theme.warning }],
          ]}
          onPress={() => setActiveTab('badges')}
          activeOpacity={0.7}
        >
          <Ionicons
            name="ribbon-outline"
            size={16}
            color={activeTab === 'badges' ? theme.warning : theme.textSecondary}
          />
          <Text
            style={[
              styles.tabBtnText,
              { color: activeTab === 'badges' ? theme.warning : theme.textSecondary },
            ]}
          >
            Badges ({profile.unlockedBadgesCount}/{profile.totalBadgesCount})
          </Text>
        </TouchableOpacity>

        <TouchableOpacity
          style={[
            styles.tabBtn,
            activeTab === 'rank' && [styles.tabBtnActive, { borderBottomColor: theme.accent }],
          ]}
          onPress={() => setActiveTab('rank')}
          activeOpacity={0.7}
        >
          <Ionicons
            name="people-outline"
            size={16}
            color={activeTab === 'rank' ? theme.accent : theme.textSecondary}
          />
          <Text
            style={[
              styles.tabBtnText,
              { color: activeTab === 'rank' ? theme.accent : theme.textSecondary },
            ]}
          >
            Eco-Rank
          </Text>
        </TouchableOpacity>
      </View>

      {/* 4. Tab Content: Carbon & Trees */}
      {activeTab === 'carbon' && (
        <View style={styles.tabContentContainer}>
          {/* Main Offset Callout Card */}
          <View style={[styles.offsetCard, { backgroundColor: 'rgba(16, 185, 129, 0.08)', borderColor: theme.successBorder }]}>
            <View style={styles.offsetHeroRow}>
              <View>
                <Text style={[styles.offsetHeroLabel, { color: theme.textSecondary }]}>
                  CO₂ EMISSIONS AVOIDED
                </Text>
                <Text style={[styles.offsetHeroValue, { color: theme.success }]}>
                  {carbon.co2AvoidedKg} <Text style={styles.offsetHeroUnit}>kg CO₂</Text>
                </Text>
              </View>
              <View style={styles.treeIconCircle}>
                <Text style={styles.treeEmojiLarge}>🌳</Text>
              </View>
            </View>

            {/* Relatable Metric Statement */}
            <View style={[styles.relatableStatementBox, { backgroundColor: theme.cardBgElevated }]}>
              <Ionicons name="sparkles" size={16} color="#10B981" />
              <Text style={[styles.relatableStatementText, { color: theme.textPrimary }]}>
                {carbon.relatableStatement}
              </Text>
            </View>

            {/* Sub-equivalents Grid */}
            <View style={styles.equivalentsGrid}>
              <View style={[styles.equivalentCell, { backgroundColor: theme.cardBgElevated }]}>
                <Ionicons name="car-outline" size={18} color={theme.accent} />
                <Text style={[styles.equivalentValue, { color: theme.textPrimary }]}>
                  {carbon.evKmEquivalent} km
                </Text>
                <Text style={[styles.equivalentLabel, { color: theme.textMuted }]}>
                  Clean EV Range
                </Text>
              </View>

              <View style={[styles.equivalentCell, { backgroundColor: theme.cardBgElevated }]}>
                <Ionicons name="phone-portrait-outline" size={18} color="#8B5CF6" />
                <Text style={[styles.equivalentValue, { color: theme.textPrimary }]}>
                  {carbon.smartphonesCharged.toLocaleString()}
                </Text>
                <Text style={[styles.equivalentLabel, { color: theme.textMuted }]}>
                  Phone Charges
                </Text>
              </View>

              <View style={[styles.equivalentCell, { backgroundColor: theme.cardBgElevated }]}>
                <Ionicons name="bulb-outline" size={18} color="#F59E0B" />
                <Text style={[styles.equivalentValue, { color: theme.textPrimary }]}>
                  {carbon.unitsSavedKwh} kWh
                </Text>
                <Text style={[styles.equivalentLabel, { color: theme.textMuted }]}>
                  Green Savings
                </Text>
              </View>
            </View>
          </View>

          {/* 7-Day Streak History Tracker */}
          <View style={styles.streakSection}>
            <View style={styles.streakSectionHeader}>
              <Text style={[styles.sectionSmallTitle, { color: theme.textSecondary }]}>
                7-DAY ECO-STREAK CALENDAR
              </Text>
              <Text style={[styles.streakStatusNote, { color: theme.success }]}>
                {profile.currentStreakDays} of 7 days active
              </Text>
            </View>

            <View style={styles.streakDaysRow}>
              {streakHistory.map(day => {
                const isCompleted = day.status === 'completed';
                const isActive = day.status === 'active';
                return (
                  <View key={day.dayIndex} style={styles.dayCol}>
                    <Text style={[styles.dayNameText, { color: theme.textSecondary }]}>
                      {day.dayName}
                    </Text>
                    <View
                      style={[
                        styles.dayCircle,
                        isCompleted
                          ? { backgroundColor: '#10B981', borderColor: '#10B981' }
                          : isActive
                          ? { backgroundColor: theme.primaryLight || '#CCFBF1', borderColor: theme.primary }
                          : { backgroundColor: theme.cardBgElevated, borderColor: theme.cardBorder },
                      ]}
                    >
                      {isCompleted ? (
                        <Ionicons name="checkmark" size={14} color="#FFFFFF" />
                      ) : isActive ? (
                        <Text style={styles.activeDotText}>•</Text>
                      ) : (
                        <Text style={[styles.pendingDotText, { color: theme.textMuted }]}>-</Text>
                      )}
                    </View>
                    <Text style={[styles.daySavedText, { color: theme.textMuted }]}>
                      {day.co2SavedKg}kg
                    </Text>
                  </View>
                );
              })}
            </View>
          </View>
        </View>
      )}

      {/* 5. Tab Content: Eco-Badges Catalog */}
      {activeTab === 'badges' && (
        <View style={styles.tabContentContainer}>
          <Text style={[styles.badgesIntroText, { color: theme.textSecondary }]}>
            Earn recognized sustainability credentials mapped to your smart meter consumption habits.
          </Text>

          <View style={styles.badgesGrid}>
            {badges.map(badge => {
              const isUnlocked = badge.unlocked;
              const tierColor =
                badge.tier === 'Platinum'
                  ? '#A855F7'
                  : badge.tier === 'Gold'
                  ? '#F59E0B'
                  : badge.tier === 'Silver'
                  ? '#94A3B8'
                  : '#CD7F32';

              return (
                <TouchableOpacity
                  key={badge.id}
                  style={[
                    styles.badgeCard,
                    {
                      backgroundColor: theme.cardBgElevated,
                      borderColor: isUnlocked ? tierColor : theme.cardBorder,
                      opacity: isUnlocked ? 1.0 : 0.75,
                    },
                  ]}
                  onPress={() => setSelectedBadge(badge)}
                  activeOpacity={0.7}
                >
                  <View style={styles.badgeTopRow}>
                    <Text style={styles.badgeEmoji}>{badge.emoji}</Text>
                    <View
                      style={[
                        styles.tierTag,
                        {
                          backgroundColor: isUnlocked ? `${tierColor}20` : 'transparent',
                          borderColor: tierColor,
                        },
                      ]}
                    >
                      <Text style={[styles.tierTagText, { color: tierColor }]}>
                        {badge.tier}
                      </Text>
                    </View>
                  </View>

                  <Text style={[styles.badgeTitle, { color: theme.textPrimary }]} numberOfLines={1}>
                    {badge.title}
                  </Text>
                  <Text style={[styles.badgeDesc, { color: theme.textSecondary }]} numberOfLines={2}>
                    {badge.description}
                  </Text>

                  {/* Progress or Unlocked Banner */}
                  <View style={styles.badgeBottomRow}>
                    {isUnlocked ? (
                      <View style={styles.unlockedBadgeBadge}>
                        <Ionicons name="checkmark-circle" size={13} color="#10B981" />
                        <Text style={styles.unlockedText}>Unlocked</Text>
                      </View>
                    ) : (
                      <View style={styles.badgeProgressContainer}>
                        <View style={[styles.badgeProgressTrack, { backgroundColor: theme.chartGrid || '#334155' }]}>
                          <View
                            style={[
                              styles.badgeProgressFill,
                              { width: `${badge.progress}%`, backgroundColor: theme.primary },
                            ]}
                          />
                        </View>
                        <Text style={[styles.badgeProgressLabel, { color: theme.textMuted }]}>
                          {Math.round(badge.progress)}%
                        </Text>
                      </View>
                    )}
                  </View>
                </TouchableOpacity>
              );
            })}
          </View>
        </View>
      )}

      {/* 6. Tab Content: Neighborhood Benchmark (Eco-Rank) */}
      {activeTab === 'rank' && (
        <View style={styles.tabContentContainer}>
          {/* Headline Rank Banner */}
          <View style={[styles.neighborhoodHero, { backgroundColor: 'rgba(2, 132, 199, 0.08)', borderColor: theme.accent }]}>
            <View style={styles.rankBadgeRow}>
              <View style={[styles.percentilePill, { backgroundColor: theme.accent }]}>
                <Ionicons name="trophy-outline" size={14} color="#FFFFFF" />
                <Text style={styles.percentilePillText}>
                  {neighborhood.percentileBadge}
                </Text>
              </View>
              <Text style={[styles.localityText, { color: theme.textSecondary }]}>
                {neighborhood.locality} Feeder (1,240 homes)
              </Text>
            </View>

            <Text style={[styles.comparisonHeadline, { color: theme.textPrimary }]}>
              {neighborhood.comparisonStatement}
            </Text>
          </View>

          {/* Comparative Distribution Bars */}
          <View style={styles.distributionContainer}>
            <Text style={[styles.sectionSmallTitle, { color: theme.textSecondary, marginBottom: 10 }]}>
              COMMUNITY USAGE BENCHMARK (KWH / MONTH)
            </Text>

            {neighborhood.distribution.map((item, idx) => {
              const maxKwh = 360.0;
              const barWidth = Math.min(100, Math.round((item.kwh / maxKwh) * 100));
              const isUser = item.isUser;

              return (
                <View key={idx} style={styles.distBarRow}>
                  <View style={styles.distLabelWrap}>
                    <Text
                      style={[
                        styles.distLabelText,
                        {
                          color: isUser ? theme.success : theme.textSecondary,
                          fontWeight: isUser ? '700' : '500',
                        },
                      ]}
                    >
                      {item.tier}
                    </Text>
                    <Text
                      style={[
                        styles.distKwhText,
                        {
                          color: isUser ? theme.success : theme.textPrimary,
                          fontWeight: isUser ? '700' : '600',
                        },
                      ]}
                    >
                      {item.kwh} kWh
                    </Text>
                  </View>

                  <View style={[styles.distBarTrack, { backgroundColor: theme.chartGrid || '#1E293B' }]}>
                    <View
                      style={[
                        styles.distBarFill,
                        {
                          width: `${barWidth}%`,
                          backgroundColor: isUser
                            ? theme.success
                            : item.tier.includes('Top 10')
                            ? '#3B82F6'
                            : '#64748B',
                        },
                      ]}
                    />
                  </View>
                </View>
              );
            })}
          </View>
        </View>
      )}

      {/* Auto-Completed Quest Notification Banner */}
      {completedNotif && (
        <Animated.View
          style={[
            styles.questCompletedBanner,
            {
              transform: [{ scale: verifiedPulse }],
              backgroundColor: theme.successBg || '#DCFCE7',
              borderColor: theme.success || '#16A34A',
            },
          ]}
        >
          <Ionicons name="trophy" size={18} color={theme.success || '#16A34A'} />
          <View style={{ flex: 1 }}>
            <Text style={[styles.questCompletedNotifTitle, { color: theme.success || '#15803D' }]}>
              {completedNotif.title}
            </Text>
            <Text style={[styles.questCompletedNotifMsg, { color: theme.textPrimary }]}>
              {completedNotif.message}
            </Text>
          </View>
          <TouchableOpacity onPress={() => setCompletedNotif(null)} hitSlop={{ top: 8, bottom: 8, left: 8, right: 8 }}>
            <Ionicons name="close" size={16} color={theme.textSecondary} />
          </TouchableOpacity>
        </Animated.View>
      )}

      {/* 7. Daily Eco-Quest Card */}
      {dailyQuest && (
        <View
          style={[
            styles.questCard,
            {
              backgroundColor: theme.cardBgElevated,
              borderColor: dailyQuest.isCompleted ? theme.success : theme.cardBorder,
            },
          ]}
        >
          <View style={styles.questHeaderRow}>
            <View style={styles.questTitleRow}>
              <Ionicons
                name={dailyQuest.isCompleted ? 'checkmark-circle' : 'flash-outline'}
                size={16}
                color={dailyQuest.isCompleted ? theme.success : '#F59E0B'}
              />
              <Text style={[styles.questTitleText, { color: theme.textPrimary }]}>
                {dailyQuest.title}
              </Text>
            </View>
            <View
              style={[
                styles.questRewardPill,
                dailyQuest.isCompleted && { backgroundColor: theme.successBg || '#DCFCE7' },
              ]}
            >
              <Text
                style={[
                  styles.questRewardText,
                  dailyQuest.isCompleted && { color: theme.success || '#15803D' },
                ]}
              >
                {dailyQuest.isCompleted || dailyQuest.locked ? 'LOCKED · DONE' : `+${dailyQuest.rewardPoints} XP`}
              </Text>
            </View>
          </View>
          <Text style={[styles.questDescText, { color: theme.textSecondary }]}>
            {dailyQuest.description}
          </Text>
          {typeof dailyQuest.progressPct === 'number' && (
            <View style={{ marginTop: 8 }}>
              <View style={styles.questProgressMetaRow}>
                <Text style={[styles.questTimeText, { color: theme.textSecondary }]}>
                  {dailyQuest.progressLabel || 'Tracking progress'}
                </Text>
                <Text style={[styles.questTimeText, { color: dailyQuest.isCompleted ? theme.success : theme.primary, fontWeight: '700' }]}>
                  {Math.round(dailyQuest.progressPct)}%
                </Text>
              </View>
              <View style={[styles.questProgressTrack, { backgroundColor: theme.cardHover || '#1E293B' }]}>
                <View
                  style={[
                    styles.questProgressFill,
                    {
                      width: `${Math.min(100, Math.max(0, dailyQuest.progressPct))}%`,
                      backgroundColor: dailyQuest.isCompleted ? theme.success : theme.primary,
                    },
                  ]}
                />
              </View>
            </View>
          )}
          <View style={styles.questFooterRow}>
            <Text style={[styles.questTimeText, { color: theme.textMuted }]}>
              {dailyQuest.isCompleted || dailyQuest.locked ? '🔒 Locked until next cycle' : `⏳ ${dailyQuest.timeRemaining}`}
            </Text>
            <Text style={[styles.questCo2Badge, { color: theme.success }]}>
              🌱 Offsets ~{dailyQuest.rewardCo2Kg} kg CO₂
            </Text>
          </View>
        </View>
      )}

      {/* 7b. Live Auto-Tracked Energy Quests */}
      {Array.isArray(data?.quests) && data.quests.length > 0 && (
        <View style={{ gap: 8, marginTop: 12 }}>
          <Text style={[styles.sectionSmallTitle, { color: theme.textSecondary }]}>
            LIVE ENERGY QUESTS (AUTO-TRACKED)
          </Text>
          {data.quests.map(q => {
            const st = q.validation_status || 'AVAILABLE';
            const isVerified = st === 'VERIFIED';
            const progressPct = typeof q.progress_pct === 'number' ? q.progress_pct : isVerified ? 100 : 0;
            const isOnTheWay = !isVerified && progressPct > 0;
            const statusLabel = isVerified || q.locked
              ? 'LOCKED · DONE'
              : isOnTheWay
              ? 'ON THE WAY'
              : 'ACTIVE';
            const badgeBg = isVerified
              ? theme.successBg
              : isOnTheWay
              ? theme.primaryLight
              : theme.cardHover;
            const badgeColor = isVerified
              ? theme.success
              : isOnTheWay
              ? theme.primary
              : theme.textSecondary;

            const Wrapper = isVerified ? Animated.View : View;
            const wrapperStyle = isVerified ? { transform: [{ scale: verifiedPulse }] } : {};

            return (
              <Wrapper
                key={q.quest_id}
                style={[
                  styles.questCard,
                  wrapperStyle,
                  {
                    marginTop: 2,
                    backgroundColor: theme.cardBgElevated,
                    borderColor: isVerified
                      ? theme.success
                      : isOnTheWay
                      ? theme.primary
                      : theme.cardBorder,
                  },
                ]}
              >
                <View style={styles.questHeaderRow}>
                  <View style={styles.questTitleRow}>
                    <Ionicons
                      name={isVerified ? 'checkmark-circle' : q.icon || 'flash-outline'}
                      size={15}
                      color={isVerified ? theme.success : theme.primary}
                    />
                    <Text style={[styles.questTitleText, { color: theme.textPrimary }]}>{q.title}</Text>
                  </View>
                  <View style={[styles.questRewardPill, { backgroundColor: badgeBg }]}>
                    <Text style={[styles.questRewardText, { color: badgeColor }]}>{statusLabel}</Text>
                  </View>
                </View>

                <Text style={[styles.questDescText, { color: theme.textPrimary }]}>
                  {q.action_required}
                </Text>
                <Text style={[styles.questTimeText, { color: theme.textSecondary, marginTop: 2 }]}>
                  {q.why_saves_energy}
                </Text>

                {/* Progress Bar */}
                <View style={{ marginTop: 8 }}>
                  <View style={styles.questProgressMetaRow}>
                    <Text style={[styles.questTimeText, { color: theme.textSecondary }]}>
                      {q.progress_label || 'Monitoring live telemetry'}
                    </Text>
                    <Text
                      style={[
                        styles.questTimeText,
                        { color: isVerified ? theme.success : theme.primary, fontWeight: '700' },
                      ]}
                    >
                      {Math.round(progressPct)}%
                    </Text>
                  </View>
                  <View style={[styles.questProgressTrack, { backgroundColor: theme.cardHover || '#1E293B' }]}>
                    <View
                      style={[
                        styles.questProgressFill,
                        {
                          width: `${Math.min(100, Math.max(0, progressPct))}%`,
                          backgroundColor: isVerified ? theme.success : theme.primary,
                        },
                      ]}
                    />
                  </View>
                </View>

                {/* LLM-Generated Motivational Hint */}
                {!!q.motivational_hint && (
                  <View
                    style={[
                      styles.questHintBox,
                      {
                        backgroundColor: theme.cardHover || 'rgba(20, 184, 166, 0.08)',
                        borderColor: theme.cardBorder,
                      },
                    ]}
                  >
                    <Ionicons name="sparkles-outline" size={14} color={theme.primary} style={{ marginTop: 1 }} />
                    <Text style={[styles.questHintText, { color: theme.textSecondary }]}>
                      {q.motivational_hint}
                    </Text>
                  </View>
                )}

                <View style={styles.questFooterRow}>
                  <Text style={[styles.questTimeText, { color: theme.textMuted }]}>
                    ⏱ {q.expected_duration_minutes} min · +{q.reward_points} XP
                  </Text>
                  {isVerified || q.locked ? (
                    <Text style={[styles.questCo2Badge, { color: theme.success }]}>
                      🔒 Completed · Unlocks next cycle (+{q.reward_points} XP)
                    </Text>
                  ) : (
                    <Text style={[styles.questTimeText, { color: isOnTheWay ? theme.primary : theme.textMuted }]}>
                      {q.remaining_label || 'Auto-completes on target'}
                    </Text>
                  )}
                </View>
              </Wrapper>
            );
          })}
        </View>
      )}

      {/* 8. Interactive 1-Tap Action Logging */}
      <View style={styles.actionSection}>
        <Text style={[styles.sectionSmallTitle, { color: theme.textSecondary, marginBottom: 4 }]}>
          LOG TODAY'S ECO-ACTION (+XP)
        </Text>
        <Text style={[styles.questTimeText, { color: theme.textMuted, marginBottom: 8 }]}>
          Daily actions lock once logged/completed and unlock in the next daily cycle.
        </Text>

        {actionSuccessMsg && (
          <View style={[styles.successBanner, { backgroundColor: '#DCFCE7', borderColor: '#86EFAC' }]}>
            <Ionicons name="checkmark-circle" size={16} color="#16A34A" />
            <Text style={[styles.successBannerText, { color: '#15803D' }]}>
              {actionSuccessMsg}
            </Text>
          </View>
        )}

        <View style={styles.actionChipsWrap}>
          {actionOptions.map(action => {
            const isLocked = Boolean(
              action.locked ||
                action.completedToday ||
                action.status === 'VERIFIED' ||
                action.status === 'PENDING'
            );
            const isCompleted = Boolean(action.completedToday || action.status === 'VERIFIED');
            return (
              <TouchableOpacity
                key={action.id}
                style={[
                  styles.actionChip,
                  {
                    backgroundColor: isLocked ? (theme.inputBg || theme.cardHover) : theme.cardBgElevated,
                    borderColor: isCompleted ? theme.success : theme.cardBorder,
                    opacity: isLocked ? 0.78 : 1,
                  },
                ]}
                onPress={() => handleLogAction(action.id)}
                activeOpacity={0.7}
                disabled={loggingAction || isLocked}
              >
                <Ionicons
                  name={isCompleted ? 'checkmark-circle' : isLocked ? 'lock-closed' : action.icon}
                  size={15}
                  color={isCompleted ? theme.success : isLocked ? theme.textMuted : theme.primary}
                />
                <Text
                  style={[
                    styles.actionChipLabel,
                    { color: isLocked ? theme.textSecondary : theme.textPrimary },
                  ]}
                >
                  {action.label}
                </Text>
                <View
                  style={[
                    styles.actionPointsPill,
                    {
                      backgroundColor: isCompleted
                        ? (theme.successBg || '#DCFCE7')
                        : isLocked
                        ? (theme.cardHover || '#E2E8F0')
                        : (theme.primaryLight || '#CCFBF1'),
                    },
                  ]}
                >
                  <Text
                    style={[
                      styles.actionPointsText,
                      {
                        color: isCompleted
                          ? (theme.success || '#15803D')
                          : isLocked
                          ? theme.textSecondary
                          : theme.primary,
                      },
                    ]}
                  >
                    {isCompleted ? 'DONE' : isLocked ? 'LOCKED' : `+${action.points}`}
                  </Text>
                </View>
              </TouchableOpacity>
            );
          })}
        </View>
      </View>

      {/* 9. Assistant AI Action CTA */}
      <TouchableOpacity
        style={[styles.assistantBtn, { backgroundColor: theme.primary }]}
        onPress={() =>
          onAskAssistant &&
          onAskAssistant(
            'How can I optimize my energy use to reach the Top 10% Eco-Rank in Mathura West and save more CO2?'
          )
        }
        activeOpacity={0.8}
      >
        <Ionicons name="chatbubble-ellipses-outline" size={18} color="#FFFFFF" />
        <Text style={styles.assistantBtnText}>
          Ask AI How to Reach Top 10% Eco-Rank
        </Text>
        <Ionicons name="arrow-forward" size={16} color="#FFFFFF" />
      </TouchableOpacity>

      {/* Badge Detail Modal */}
      {selectedBadge && (
        <Modal
          visible={!!selectedBadge}
          transparent={true}
          animationType="fade"
          onRequestClose={() => setSelectedBadge(null)}
        >
          <View style={styles.modalOverlay}>
            <View style={[styles.modalCard, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
              <View style={styles.modalHeader}>
                <Text style={styles.modalEmoji}>{selectedBadge.emoji}</Text>
                <TouchableOpacity
                  onPress={() => setSelectedBadge(null)}
                  style={styles.modalCloseBtn}
                >
                  <Ionicons name="close" size={22} color={theme.textSecondary} />
                </TouchableOpacity>
              </View>

              <Text style={[styles.modalTitle, { color: theme.textPrimary }]}>
                {selectedBadge.title}
              </Text>

              <View style={styles.modalTagRow}>
                <View style={[styles.modalTierPill, { backgroundColor: '#FEF3C7' }]}>
                  <Text style={[styles.modalTierText, { color: '#B45309' }]}>
                    {selectedBadge.tier} Tier
                  </Text>
                </View>
                <View style={[styles.modalCategoryPill, { backgroundColor: theme.cardBgElevated }]}>
                  <Text style={[styles.modalCategoryText, { color: theme.textSecondary }]}>
                    {selectedBadge.category}
                  </Text>
                </View>
                <View style={[styles.modalPointsPill, { backgroundColor: '#DCFCE7' }]}>
                  <Text style={[styles.modalPointsText, { color: '#15803D' }]}>
                    +{selectedBadge.pointsReward} XP
                  </Text>
                </View>
              </View>

              <Text style={[styles.modalDesc, { color: theme.textSecondary }]}>
                {selectedBadge.description}
              </Text>

              <View style={[styles.modalCriteriaBox, { backgroundColor: theme.cardBgElevated }]}>
                <Text style={[styles.criteriaTitle, { color: theme.textMuted }]}>
                  REQUIREMENT TO UNLOCK:
                </Text>
                <Text style={[styles.criteriaText, { color: theme.textPrimary }]}>
                  {selectedBadge.criteria}
                </Text>
                <Text style={[styles.criteriaStatus, { color: selectedBadge.unlocked ? theme.success : theme.warning }]}>
                  Status: {selectedBadge.statusText}
                </Text>
              </View>

              <TouchableOpacity
                style={[styles.modalConfirmBtn, { backgroundColor: theme.primary }]}
                onPress={() => setSelectedBadge(null)}
              >
                <Text style={styles.modalConfirmText}>Got It</Text>
              </TouchableOpacity>
            </View>
          </View>
        </Modal>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  card: {
    borderRadius: 16,
    borderWidth: 1,
    padding: 18,
    marginVertical: 12,
  },
  loadingContainer: {
    padding: 24,
    alignItems: 'center',
    justifyContent: 'center',
  },
  loadingText: {
    marginTop: 10,
    fontSize: 13,
  },
  headerRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  headerLeft: {
    flex: 1,
  },
  titleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
  },
  badgeIconLarge: {
    fontSize: 26,
  },
  cardTitle: {
    fontSize: 17,
    fontWeight: '700',
    letterSpacing: 0.2,
  },
  cardSubtitle: {
    fontSize: 12,
    marginTop: 2,
  },
  streakPill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    paddingHorizontal: 10,
    paddingVertical: 5,
    borderRadius: 20,
    borderWidth: 1,
  },
  fireEmoji: {
    fontSize: 14,
  },
  streakPillText: {
    fontSize: 12,
    fontWeight: '700',
  },
  levelBanner: {
    marginTop: 14,
    padding: 12,
    borderRadius: 12,
    borderWidth: 1,
  },
  levelInfoRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 8,
  },
  levelTitleWrap: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
  },
  levelNumberBadge: {
    paddingHorizontal: 7,
    paddingVertical: 2,
    borderRadius: 6,
  },
  levelNumberText: {
    color: '#FFFFFF',
    fontSize: 11,
    fontWeight: '800',
  },
  levelNameText: {
    fontSize: 13,
    fontWeight: '700',
  },
  xpText: {
    fontSize: 12,
    fontWeight: '500',
  },
  progressBarTrack: {
    height: 7,
    borderRadius: 4,
    overflow: 'hidden',
  },
  progressBarFill: {
    height: '100%',
    borderRadius: 4,
  },
  tabsRow: {
    flexDirection: 'row',
    marginTop: 14,
    borderBottomWidth: 1,
  },
  tabBtn: {
    flex: 1,
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 6,
    paddingVertical: 10,
    borderBottomWidth: 2,
    borderBottomColor: 'transparent',
  },
  tabBtnActive: {},
  tabBtnText: {
    fontSize: 13,
    fontWeight: '600',
  },
  tabContentContainer: {
    marginTop: 14,
  },
  offsetCard: {
    padding: 14,
    borderRadius: 14,
    borderWidth: 1,
  },
  offsetHeroRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  offsetHeroLabel: {
    fontSize: 11,
    fontWeight: '700',
    letterSpacing: 0.5,
  },
  offsetHeroValue: {
    fontSize: 28,
    fontWeight: '800',
    marginTop: 2,
  },
  offsetHeroUnit: {
    fontSize: 16,
    fontWeight: '600',
  },
  treeIconCircle: {
    width: 52,
    height: 52,
    borderRadius: 26,
    backgroundColor: 'rgba(16, 185, 129, 0.15)',
    alignItems: 'center',
    justifyContent: 'center',
  },
  treeEmojiLarge: {
    fontSize: 28,
  },
  relatableStatementBox: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    padding: 10,
    borderRadius: 10,
    marginTop: 12,
  },
  relatableStatementText: {
    fontSize: 13,
    fontWeight: '600',
    flex: 1,
  },
  equivalentsGrid: {
    flexDirection: 'row',
    gap: 8,
    marginTop: 10,
  },
  equivalentCell: {
    flex: 1,
    padding: 10,
    borderRadius: 10,
    alignItems: 'center',
  },
  equivalentValue: {
    fontSize: 13,
    fontWeight: '700',
    marginTop: 4,
  },
  equivalentLabel: {
    fontSize: 10,
    marginTop: 1,
  },
  streakSection: {
    marginTop: 16,
  },
  streakSectionHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 8,
  },
  sectionSmallTitle: {
    fontSize: 11,
    fontWeight: '700',
    letterSpacing: 0.5,
  },
  streakStatusNote: {
    fontSize: 11,
    fontWeight: '600',
  },
  streakDaysRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
  },
  dayCol: {
    alignItems: 'center',
    flex: 1,
  },
  dayNameText: {
    fontSize: 11,
    marginBottom: 4,
    fontWeight: '500',
  },
  dayCircle: {
    width: 28,
    height: 28,
    borderRadius: 14,
    borderWidth: 1,
    alignItems: 'center',
    justifyContent: 'center',
  },
  activeDotText: {
    color: '#0F766E',
    fontSize: 18,
    fontWeight: '900',
  },
  pendingDotText: {
    fontSize: 12,
  },
  daySavedText: {
    fontSize: 9,
    marginTop: 3,
  },
  badgesIntroText: {
    fontSize: 12,
    marginBottom: 12,
    lineHeight: 17,
  },
  badgesGrid: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 10,
  },
  badgeCard: {
    width: '48%',
    padding: 12,
    borderRadius: 12,
    borderWidth: 1,
  },
  badgeTopRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  badgeEmoji: {
    fontSize: 22,
  },
  tierTag: {
    paddingHorizontal: 6,
    paddingVertical: 1,
    borderRadius: 6,
    borderWidth: 1,
  },
  tierTagText: {
    fontSize: 9,
    fontWeight: '700',
  },
  badgeTitle: {
    fontSize: 13,
    fontWeight: '700',
    marginTop: 6,
  },
  badgeDesc: {
    fontSize: 11,
    marginTop: 2,
    minHeight: 28,
  },
  badgeBottomRow: {
    marginTop: 8,
  },
  unlockedBadgeBadge: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
  },
  unlockedText: {
    color: '#10B981',
    fontSize: 11,
    fontWeight: '700',
  },
  badgeProgressContainer: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  badgeProgressTrack: {
    flex: 1,
    height: 5,
    borderRadius: 3,
    overflow: 'hidden',
  },
  badgeProgressFill: {
    height: '100%',
    borderRadius: 3,
  },
  badgeProgressLabel: {
    fontSize: 10,
    fontWeight: '600',
  },
  neighborhoodHero: {
    padding: 14,
    borderRadius: 12,
    borderWidth: 1,
    marginBottom: 14,
  },
  rankBadgeRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    marginBottom: 6,
  },
  percentilePill: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 12,
  },
  percentilePillText: {
    color: '#FFFFFF',
    fontSize: 11,
    fontWeight: '700',
  },
  localityText: {
    fontSize: 11,
  },
  comparisonHeadline: {
    fontSize: 14,
    fontWeight: '700',
    lineHeight: 20,
  },
  distributionContainer: {
    marginTop: 4,
  },
  distBarRow: {
    marginBottom: 10,
  },
  distLabelWrap: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    marginBottom: 4,
  },
  distLabelText: {
    fontSize: 12,
  },
  distKwhText: {
    fontSize: 12,
  },
  distBarTrack: {
    height: 8,
    borderRadius: 4,
    overflow: 'hidden',
  },
  distBarFill: {
    height: '100%',
    borderRadius: 4,
  },
  questCard: {
    padding: 12,
    borderRadius: 12,
    borderWidth: 1,
    marginTop: 14,
  },
  questHeaderRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  questTitleRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
  },
  questTitleText: {
    fontSize: 13,
    fontWeight: '700',
  },
  questRewardPill: {
    backgroundColor: '#FEF3C7',
    paddingHorizontal: 8,
    paddingVertical: 2,
    borderRadius: 10,
  },
  questRewardText: {
    color: '#B45309',
    fontSize: 11,
    fontWeight: '800',
  },
  questDescText: {
    fontSize: 12,
    marginTop: 4,
    lineHeight: 16,
  },
  questFooterRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginTop: 8,
  },
  questTimeText: {
    fontSize: 11,
  },
  questCo2Badge: {
    fontSize: 11,
    fontWeight: '600',
  },
  questCompletedBanner: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 10,
    padding: 12,
    borderRadius: 12,
    borderWidth: 1.5,
    marginTop: 14,
  },
  questCompletedNotifTitle: {
    fontSize: 13,
    fontWeight: '800',
  },
  questCompletedNotifMsg: {
    fontSize: 11,
    marginTop: 2,
    lineHeight: 15,
  },
  questProgressMetaRow: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    marginBottom: 4,
  },
  questProgressTrack: {
    height: 6,
    borderRadius: 3,
    overflow: 'hidden',
  },
  questProgressFill: {
    height: '100%',
    borderRadius: 3,
  },
  questHintBox: {
    flexDirection: 'row',
    alignItems: 'flex-start',
    gap: 6,
    padding: 8,
    borderRadius: 8,
    borderWidth: 1,
    marginTop: 8,
  },
  questHintText: {
    fontSize: 11,
    lineHeight: 15,
    flex: 1,
  },
  actionSection: {
    marginTop: 14,
  },
  successBanner: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    padding: 8,
    borderRadius: 8,
    borderWidth: 1,
    marginBottom: 8,
  },
  successBannerText: {
    fontSize: 11,
    fontWeight: '600',
    flex: 1,
  },
  actionChipsWrap: {
    flexDirection: 'row',
    flexWrap: 'wrap',
    gap: 8,
  },
  actionChip: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 6,
    paddingVertical: 7,
    paddingHorizontal: 10,
    borderRadius: 10,
    borderWidth: 1,
  },
  actionChipLabel: {
    fontSize: 11,
    fontWeight: '600',
  },
  actionPointsPill: {
    paddingHorizontal: 6,
    paddingVertical: 1,
    borderRadius: 6,
  },
  actionPointsText: {
    fontSize: 10,
    fontWeight: '800',
  },
  assistantBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 8,
    paddingVertical: 12,
    borderRadius: 12,
    marginTop: 16,
  },
  assistantBtnText: {
    color: '#FFFFFF',
    fontSize: 13,
    fontWeight: '700',
  },
  modalOverlay: {
    flex: 1,
    backgroundColor: 'rgba(0, 0, 0, 0.65)',
    justifyContent: 'center',
    alignItems: 'center',
    padding: 20,
  },
  modalCard: {
    width: '100%',
    borderRadius: 18,
    borderWidth: 1,
    padding: 20,
  },
  modalHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
  },
  modalEmoji: {
    fontSize: 36,
  },
  modalCloseBtn: {
    padding: 4,
  },
  modalTitle: {
    fontSize: 18,
    fontWeight: '800',
    marginTop: 10,
  },
  modalTagRow: {
    flexDirection: 'row',
    gap: 8,
    marginTop: 8,
  },
  modalTierPill: {
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 8,
  },
  modalTierText: {
    fontSize: 11,
    fontWeight: '700',
  },
  modalCategoryPill: {
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 8,
  },
  modalCategoryText: {
    fontSize: 11,
    fontWeight: '600',
  },
  modalPointsPill: {
    paddingHorizontal: 8,
    paddingVertical: 3,
    borderRadius: 8,
  },
  modalPointsText: {
    fontSize: 11,
    fontWeight: '800',
  },
  modalDesc: {
    fontSize: 13,
    marginTop: 12,
    lineHeight: 18,
  },
  modalCriteriaBox: {
    padding: 12,
    borderRadius: 10,
    marginTop: 14,
  },
  criteriaTitle: {
    fontSize: 10,
    fontWeight: '700',
    letterSpacing: 0.5,
  },
  criteriaText: {
    fontSize: 12,
    fontWeight: '600',
    marginTop: 3,
  },
  criteriaStatus: {
    fontSize: 11,
    fontWeight: '700',
    marginTop: 6,
  },
  modalConfirmBtn: {
    paddingVertical: 12,
    borderRadius: 10,
    alignItems: 'center',
    marginTop: 16,
  },
  modalConfirmText: {
    color: '#FFFFFF',
    fontSize: 14,
    fontWeight: '700',
  },
});
