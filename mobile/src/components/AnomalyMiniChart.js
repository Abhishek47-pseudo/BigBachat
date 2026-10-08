import React from 'react';
import { View } from 'react-native';
import Svg, { Path, Circle } from 'react-native-svg';
import { useTheme } from '../theme/ThemeContext';

export default function AnomalyMiniChart({ trend, expectedTrend, width = 76, height = 36, isHigh = true }) {
  const { theme } = useTheme();

  if (!trend || trend.length === 0) return null;

  const allVals = [...trend, ...(expectedTrend || [])];
  const minVal = Math.min(...allVals) * 0.98;
  const maxVal = Math.max(...allVals) * 1.02;

  const getX = i => (i / (trend.length - 1)) * (width - 8) + 4;
  const getY = v => height - 6 - ((v - minVal) / (maxVal - minVal)) * (height - 12);

  let pathActual = '';
  let pathExp = '';

  trend.forEach((v, i) => {
    const x = getX(i);
    const y = getY(v);
    if (i === 0) pathActual = `M ${x} ${y}`;
    else pathActual += ` L ${x} ${y}`;
  });

  if (expectedTrend) {
    expectedTrend.forEach((v, i) => {
      const x = getX(i);
      const y = getY(v);
      if (i === 0) pathExp = `M ${x} ${y}`;
      else pathExp += ` L ${x} ${y}`;
    });
  }

  // Peak index
  const peakIndex = trend.indexOf(Math.max(...trend));
  const peakX = getX(peakIndex);
  const peakY = getY(trend[peakIndex]);

  return (
    <View style={{ width, height }}>
      <Svg width={width} height={height}>
        {pathExp ? (
          <Path
            d={pathExp}
            fill="none"
            stroke={theme.textMuted}
            strokeWidth="1.2"
            strokeDasharray="2 2"
          />
        ) : null}
        <Path
          d={pathActual}
          fill="none"
          stroke={isHigh ? theme.danger : theme.warning}
          strokeWidth="2"
          strokeLinecap="round"
        />
        <Circle
          cx={peakX}
          cy={peakY}
          r={3}
          fill={isHigh ? theme.danger : theme.warning}
          stroke={theme.cardBg}
          strokeWidth="1"
        />
      </Svg>
    </View>
  );
}
