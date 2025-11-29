/**
 * Home Screen - Main entry point for the app
 */

import React, { useState, useEffect } from 'react';
import {
  View,
  Text,
  StyleSheet,
  TouchableOpacity,
  Alert,
  ActivityIndicator,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import * as Location from 'expo-location';
import { useNavigation } from '@react-navigation/native';
import { NativeStackNavigationProp } from '@react-navigation/native-stack';

import { apiService, Coordinates } from '../services';

type RootStackParamList = {
  Home: undefined;
  Camera: undefined;
  AddressList: { addresses: string[] };
  Route: { addresses: string[]; startLocation: Coordinates };
};

type HomeScreenNavigationProp = NativeStackNavigationProp<RootStackParamList, 'Home'>;

export default function HomeScreen() {
  const navigation = useNavigation<HomeScreenNavigationProp>();
  const [location, setLocation] = useState<Coordinates | null>(null);
  const [locationLoading, setLocationLoading] = useState(true);
  const [apiHealthy, setApiHealthy] = useState<boolean | null>(null);

  useEffect(() => {
    checkAPIHealth();
    getLocation();
  }, []);

  const checkAPIHealth = async () => {
    const healthy = await apiService.healthCheck();
    setApiHealthy(healthy);
  };

  const getLocation = async () => {
    try {
      const { status } = await Location.requestForegroundPermissionsAsync();
      
      if (status !== 'granted') {
        Alert.alert(
          'Permission Required',
          'Location permission is needed to optimize routes from your current position.'
        );
        setLocationLoading(false);
        return;
      }

      const currentLocation = await Location.getCurrentPositionAsync({
        accuracy: Location.Accuracy.Balanced,
      });

      setLocation({
        latitude: currentLocation.coords.latitude,
        longitude: currentLocation.coords.longitude,
      });
    } catch (error) {
      console.error('Error getting location:', error);
      Alert.alert('Error', 'Failed to get your current location.');
    } finally {
      setLocationLoading(false);
    }
  };

  const handleCapturePress = () => {
    navigation.navigate('Camera');
  };

  const handleDemoPress = async () => {
    // Demo with sample addresses
    const sampleAddresses = [
      '1 Infinite Loop, Cupertino, CA',
      '1600 Amphitheatre Parkway, Mountain View, CA',
      '1 Hacker Way, Menlo Park, CA',
    ];

    if (!location) {
      Alert.alert('Location Required', 'Please wait for your location to be determined.');
      return;
    }

    navigation.navigate('Route', {
      addresses: sampleAddresses,
      startLocation: location,
    });
  };

  return (
    <SafeAreaView style={styles.container}>
      <View style={styles.header}>
        <Text style={styles.title}>📍 Route Optimizer</Text>
        <Text style={styles.subtitle}>
          Extract addresses from images and optimize your delivery route
        </Text>
      </View>

      {/* Status indicators */}
      <View style={styles.statusContainer}>
        <View style={styles.statusItem}>
          <View
            style={[
              styles.statusDot,
              apiHealthy === null
                ? styles.statusPending
                : apiHealthy
                ? styles.statusGood
                : styles.statusBad,
            ]}
          />
          <Text style={styles.statusText}>
            API: {apiHealthy === null ? 'Checking...' : apiHealthy ? 'Connected' : 'Offline'}
          </Text>
        </View>

        <View style={styles.statusItem}>
          <View
            style={[
              styles.statusDot,
              locationLoading
                ? styles.statusPending
                : location
                ? styles.statusGood
                : styles.statusBad,
            ]}
          />
          <Text style={styles.statusText}>
            GPS: {locationLoading ? 'Getting...' : location ? 'Ready' : 'Unavailable'}
          </Text>
        </View>
      </View>

      {/* Location display */}
      {location && (
        <View style={styles.locationCard}>
          <Text style={styles.locationLabel}>Your Location</Text>
          <Text style={styles.locationCoords}>
            {location.latitude.toFixed(6)}, {location.longitude.toFixed(6)}
          </Text>
        </View>
      )}

      {/* Main actions */}
      <View style={styles.actionsContainer}>
        <TouchableOpacity
          style={[styles.actionButton, styles.primaryButton]}
          onPress={handleCapturePress}
          disabled={!apiHealthy}
        >
          <Text style={styles.actionButtonIcon}>📷</Text>
          <Text style={styles.actionButtonText}>Capture Addresses</Text>
          <Text style={styles.actionButtonSubtext}>
            Take a photo of addresses to extract
          </Text>
        </TouchableOpacity>

        <TouchableOpacity
          style={[styles.actionButton, styles.secondaryButton]}
          onPress={handleDemoPress}
          disabled={!location || !apiHealthy}
        >
          <Text style={styles.actionButtonIcon}>🗺️</Text>
          <Text style={[styles.actionButtonText, styles.secondaryButtonText]}>
            Try Demo Route
          </Text>
          <Text style={[styles.actionButtonSubtext, styles.secondaryButtonSubtext]}>
            See route optimization with sample addresses
          </Text>
        </TouchableOpacity>
      </View>

      {/* API connection error */}
      {apiHealthy === false && (
        <View style={styles.errorBanner}>
          <Text style={styles.errorText}>
            ⚠️ Cannot connect to server. Please check your connection.
          </Text>
          <TouchableOpacity onPress={checkAPIHealth}>
            <Text style={styles.retryText}>Tap to retry</Text>
          </TouchableOpacity>
        </View>
      )}
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#f5f5f5',
  },
  header: {
    padding: 20,
    backgroundColor: '#1a73e8',
  },
  title: {
    fontSize: 28,
    fontWeight: 'bold',
    color: '#fff',
    marginBottom: 8,
  },
  subtitle: {
    fontSize: 16,
    color: '#e3f2fd',
  },
  statusContainer: {
    flexDirection: 'row',
    justifyContent: 'space-around',
    padding: 16,
    backgroundColor: '#fff',
    borderBottomWidth: 1,
    borderBottomColor: '#e0e0e0',
  },
  statusItem: {
    flexDirection: 'row',
    alignItems: 'center',
  },
  statusDot: {
    width: 10,
    height: 10,
    borderRadius: 5,
    marginRight: 8,
  },
  statusGood: {
    backgroundColor: '#4caf50',
  },
  statusBad: {
    backgroundColor: '#f44336',
  },
  statusPending: {
    backgroundColor: '#ff9800',
  },
  statusText: {
    fontSize: 14,
    color: '#666',
  },
  locationCard: {
    margin: 16,
    padding: 16,
    backgroundColor: '#fff',
    borderRadius: 12,
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.1,
    shadowRadius: 4,
    elevation: 3,
  },
  locationLabel: {
    fontSize: 14,
    color: '#666',
    marginBottom: 4,
  },
  locationCoords: {
    fontSize: 16,
    fontWeight: '600',
    color: '#333',
  },
  actionsContainer: {
    flex: 1,
    padding: 16,
    justifyContent: 'center',
  },
  actionButton: {
    padding: 24,
    borderRadius: 16,
    marginBottom: 16,
    alignItems: 'center',
  },
  primaryButton: {
    backgroundColor: '#1a73e8',
  },
  secondaryButton: {
    backgroundColor: '#fff',
    borderWidth: 2,
    borderColor: '#1a73e8',
  },
  actionButtonIcon: {
    fontSize: 48,
    marginBottom: 12,
  },
  actionButtonText: {
    fontSize: 20,
    fontWeight: 'bold',
    color: '#fff',
    marginBottom: 4,
  },
  secondaryButtonText: {
    color: '#1a73e8',
  },
  actionButtonSubtext: {
    fontSize: 14,
    color: '#e3f2fd',
    textAlign: 'center',
  },
  secondaryButtonSubtext: {
    color: '#666',
  },
  errorBanner: {
    backgroundColor: '#ffebee',
    padding: 16,
    alignItems: 'center',
  },
  errorText: {
    color: '#c62828',
    fontSize: 14,
    marginBottom: 8,
  },
  retryText: {
    color: '#1a73e8',
    fontWeight: '600',
  },
});
