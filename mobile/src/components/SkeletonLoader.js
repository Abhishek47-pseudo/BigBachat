import React, { useEffect, useRef } from 'react';
import { View, Animated, StyleSheet } from 'react-native';
import { useTheme } from '../theme/ThemeContext';

export function SkeletonBox({ width = '100%', height = 20, borderRadius = 8, style }) {
  const { theme } = useTheme();
  const opacityAnim = useRef(new Animated.Value(0.3)).current;

  useEffect(() => {
    const loop = Animated.loop(
      Animated.sequence([
        Animated.timing(opacityAnim, {
          toValue: 0.8,
          duration: 750,
          useNativeDriver: true,
        }),
        Animated.timing(opacityAnim, {
          toValue: 0.3,
          duration: 750,
          useNativeDriver: true,
        }),
      ])
    );
    loop.start();
    return () => loop.stop();
  }, [opacityAnim]);

  return (
    <Animated.View
      style={[
        {
          width,
          height,
          borderRadius,
          backgroundColor: theme.skeletonHighlight,
          opacity: opacityAnim,
        },
        style,
      ]}
    />
  );
}

export function OverviewSkeleton() {
  const { theme } = useTheme();

  return (
    <View style={styles.skeletonContainer}>
      {/* KPI Grid Skeleton */}
      <View style={styles.gridRow}>
        <View style={[styles.skeletonCard, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
          <SkeletonBox width={70} height={12} style={{ marginBottom: 12 }} />
          <SkeletonBox width={100} height={26} style={{ marginBottom: 8 }} />
          <SkeletonBox width={85} height={14} />
        </View>
        <View style={[styles.skeletonCard, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
          <SkeletonBox width={80} height={12} style={{ marginBottom: 12 }} />
          <SkeletonBox width={95} height={26} style={{ marginBottom: 8 }} />
          <SkeletonBox width={60} height={14} />
        </View>
      </View>

      <View style={styles.gridRow}>
        <View style={[styles.skeletonCard, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
          <SkeletonBox width={90} height={12} style={{ marginBottom: 12 }} />
          <SkeletonBox width={110} height={24} style={{ marginBottom: 8 }} />
          <SkeletonBox width={75} height={14} />
        </View>
        <View style={[styles.skeletonCard, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
          <SkeletonBox width={85} height={12} style={{ marginBottom: 12 }} />
          <SkeletonBox width={60} height={26} style={{ marginBottom: 8 }} />
          <SkeletonBox width={80} height={14} />
        </View>
      </View>

      {/* Chart Skeleton */}
      <View style={[styles.skeletonChartCard, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
        <SkeletonBox width={130} height={16} style={{ marginBottom: 12 }} />
        <SkeletonBox width="100%" height={120} borderRadius={12} />
      </View>

      {/* Alerts Skeleton */}
      <View style={[styles.skeletonChartCard, { backgroundColor: theme.cardBg, borderColor: theme.cardBorder }]}>
        <SkeletonBox width={100} height={16} style={{ marginBottom: 12 }} />
        <SkeletonBox width="100%" height={40} style={{ marginBottom: 8 }} />
        <SkeletonBox width="100%" height={40} />
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  skeletonContainer: {
    padding: 16,
    gap: 12,
  },
  gridRow: {
    flexDirection: 'row',
    gap: 12,
  },
  skeletonCard: {
    flex: 1,
    padding: 16,
    borderRadius: 14,
    borderWidth: 1,
  },
  skeletonChartCard: {
    padding: 16,
    borderRadius: 14,
    borderWidth: 1,
  },
});
