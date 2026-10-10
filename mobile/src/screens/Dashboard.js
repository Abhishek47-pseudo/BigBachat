import React, { useEffect, useState } from 'react';
import { View, Text, StyleSheet, ActivityIndicator, ScrollView, RefreshControl } from 'react-native';

import { API_BASE_URL } from '../services/api';

const METER_ID = 'MTR-982314-X';

export default function Dashboard() {
  const [meterData, setMeterData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);

  const fetchData = async () => {
    try {
      const res = await fetch(`${API_BASE_URL}/meters/${METER_ID}`);
      const data = await res.json();
      setMeterData(data);
    } catch (error) {
      console.error('Error fetching meter data:', error);
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  };

  useEffect(() => {
    fetchData();
    const interval = setInterval(fetchData, 3000);
    return () => clearInterval(interval);
  }, []);

  const onRefresh = () => {
    setRefreshing(true);
    fetchData();
  };

  if (loading) {
    return (
      <View style={styles.center}>
        <ActivityIndicator size="large" color="#00ffcc" />
      </View>
    );
  }

  if (!meterData) {
    return (
      <View style={styles.center}>
        <Text style={styles.errorText}>Failed to load data.</Text>
      </View>
    );
  }

  const currentReading = meterData.instantaneousReadings?.[0];
  const cumulativeReading = meterData.cumulativeReadings?.[0];

  return (
    <ScrollView 
      style={styles.container}
      refreshControl={<RefreshControl refreshing={refreshing} onRefresh={onRefresh} tintColor="#00ffcc" />}
    >
      <View style={styles.header}>
        <Text style={styles.title}>Home Energy & Meter Safety</Text>
        <Text style={styles.subtitle}>Meter ID: {meterData.id}</Text>
        <Text style={styles.status}>Status: {meterData.status === 'ACTIVE' ? 'Active & Running Safely' : meterData.status}</Text>
      </View>

      <View style={styles.card}>
        <Text style={styles.cardTitle}>Power In Use Right Now</Text>
        <View style={styles.row}>
          <View style={styles.metric}>
            <Text style={styles.value}>{currentReading?.active_power_kw?.toFixed(2) || '0.00'}</Text>
            <Text style={styles.unit}>kW (Live Power)</Text>
          </View>
          <View style={styles.metric}>
            <Text style={styles.value}>{currentReading?.reactive_power_kvar?.toFixed(2) || '0.00'}</Text>
            <Text style={styles.unit}>kVAR (Idle / Wasted)</Text>
          </View>
        </View>
      </View>

      <View style={styles.card}>
        <Text style={styles.cardTitle}>Voltage & Appliance Safety</Text>
        <View style={styles.row}>
          <View style={styles.metric}>
            <Text style={styles.value}>{currentReading?.voltage_v?.toFixed(1) || '0.0'}</Text>
            <Text style={styles.unit}>Voltage (Safe ~230V)</Text>
          </View>
          <View style={styles.metric}>
            <Text style={styles.value}>{currentReading?.current_a?.toFixed(1) || '0.0'}</Text>
            <Text style={styles.unit}>Current Flow (A)</Text>
          </View>
          <View style={styles.metric}>
            <Text style={styles.value}>{currentReading?.frequency_hz?.toFixed(2) || '0.00'}</Text>
            <Text style={styles.unit}>Grid Rhythm (50 Hz)</Text>
          </View>
        </View>
      </View>

      <View style={styles.card}>
        <Text style={styles.cardTitle}>Total Electricity Used (Bill Units)</Text>
        <Text style={styles.largeValue}>{cumulativeReading?.total_active_energy_kwh?.toFixed(2) || '0.00'} Units (kWh)</Text>
      </View>
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#0f172a', // Deep slate/navy
    padding: 20,
  },
  center: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: '#0f172a',
  },
  header: {
    marginTop: 40,
    marginBottom: 20,
  },
  title: {
    fontSize: 28,
    fontWeight: 'bold',
    color: '#f8fafc',
  },
  subtitle: {
    fontSize: 16,
    color: '#94a3b8',
    marginTop: 4,
  },
  status: {
    fontSize: 14,
    color: '#10b981', // Emerald green
    marginTop: 4,
    fontWeight: '600',
  },
  card: {
    backgroundColor: 'rgba(30, 41, 59, 0.7)',
    borderRadius: 16,
    padding: 20,
    marginBottom: 20,
    borderWidth: 1,
    borderColor: 'rgba(255, 255, 255, 0.1)',
  },
  cardTitle: {
    fontSize: 16,
    color: '#cbd5e1',
    marginBottom: 12,
  },
  row: {
    flexDirection: 'row',
    justifyContent: 'space-between',
  },
  metric: {
    alignItems: 'flex-start',
  },
  value: {
    fontSize: 24,
    fontWeight: 'bold',
    color: '#38bdf8', // Light blue
  },
  unit: {
    fontSize: 12,
    color: '#64748b',
    marginTop: 4,
  },
  largeValue: {
    fontSize: 32,
    fontWeight: 'bold',
    color: '#10b981',
  },
  errorText: {
    color: '#ef4444',
    fontSize: 16,
  }
});
