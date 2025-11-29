/**
 * Route Screen - Display optimized route on map
 */

import React, { useState, useEffect, useRef } from 'react';
import {
  View,
  Text,
  StyleSheet,
  TouchableOpacity,
  ScrollView,
  ActivityIndicator,
  Alert,
  Linking,
  Platform,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import MapView, { Marker, Polyline, PROVIDER_DEFAULT } from 'react-native-maps';
import { useNavigation, useRoute, RouteProp } from '@react-navigation/native';
import { NativeStackNavigationProp } from '@react-navigation/native-stack';

import { apiService, Coordinates, OptimizedRoute, RoutePoint } from '../services';

type RootStackParamList = {
  Home: undefined;
  Camera: undefined;
  AddressList: { ocrResult: any; imageUri: string };
  Route: { addresses: string[]; startLocation: Coordinates };
};

type RouteScreenRouteProp = RouteProp<RootStackParamList, 'Route'>;
type RouteScreenNavigationProp = NativeStackNavigationProp<RootStackParamList, 'Route'>;

export default function RouteScreen() {
  const navigation = useNavigation<RouteScreenNavigationProp>();
  const route = useRoute<RouteScreenRouteProp>();
  const { addresses, startLocation } = route.params;
  
  const mapRef = useRef<MapView>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [optimizedRoute, setOptimizedRoute] = useState<OptimizedRoute | null>(null);
  const [selectedPoint, setSelectedPoint] = useState<number | null>(null);

  useEffect(() => {
    optimizeRoute();
  }, []);

  const optimizeRoute = async () => {
    setLoading(true);
    setError(null);

    try {
      const result = await apiService.optimizeRoute(startLocation, addresses, {
        returnToStart: false,
        optimizationMode: 'fastest',
      });

      setOptimizedRoute(result);

      // Fit map to show all points
      if (mapRef.current && result.route_points.length > 0) {
        const coords = result.route_points.map((p) => ({
          latitude: p.coordinates.latitude,
          longitude: p.coordinates.longitude,
        }));

        setTimeout(() => {
          mapRef.current?.fitToCoordinates(coords, {
            edgePadding: { top: 50, right: 50, bottom: 200, left: 50 },
            animated: true,
          });
        }, 500);
      }
    } catch (err: any) {
      console.error('Route optimization error:', err);
      setError(err.message || 'Failed to optimize route');
    } finally {
      setLoading(false);
    }
  };

  const openInMaps = () => {
    if (!optimizedRoute) return;

    const waypoints = optimizedRoute.route_points
      .slice(1) // Skip start location
      .map((p) => `${p.coordinates.latitude},${p.coordinates.longitude}`)
      .join('/');

    const origin = `${startLocation.latitude},${startLocation.longitude}`;
    const destination = optimizedRoute.route_points[optimizedRoute.route_points.length - 1];
    const dest = `${destination.coordinates.latitude},${destination.coordinates.longitude}`;

    let url: string;

    if (Platform.OS === 'ios') {
      // Apple Maps
      url = `maps://?saddr=${origin}&daddr=${dest}&dirflg=d`;
    } else {
      // Google Maps
      url = `https://www.google.com/maps/dir/${origin}/${waypoints}`;
    }

    Linking.canOpenURL(url).then((supported) => {
      if (supported) {
        Linking.openURL(url);
      } else {
        Alert.alert('Error', 'Cannot open maps application');
      }
    });
  };

  const formatDuration = (minutes: number): string => {
    if (minutes < 60) {
      return `${Math.round(minutes)} min`;
    }
    const hours = Math.floor(minutes / 60);
    const mins = Math.round(minutes % 60);
    return `${hours}h ${mins}m`;
  };

  const formatDistance = (km: number): string => {
    if (km < 1) {
      return `${Math.round(km * 1000)} m`;
    }
    return `${km.toFixed(1)} km`;
  };

  const getMarkerColor = (index: number): string => {
    if (index === 0) return '#4caf50'; // Start - green
    return '#1a73e8'; // Stops - blue
  };

  if (loading) {
    return (
      <View style={styles.loadingContainer}>
        <ActivityIndicator size="large" color="#1a73e8" />
        <Text style={styles.loadingText}>Optimizing your route...</Text>
        <Text style={styles.loadingSubtext}>
          Finding the best order to visit {addresses.length} location{addresses.length !== 1 ? 's' : ''}
        </Text>
      </View>
    );
  }

  if (error) {
    return (
      <SafeAreaView style={styles.errorContainer}>
        <Text style={styles.errorIcon}>⚠️</Text>
        <Text style={styles.errorTitle}>Route Optimization Failed</Text>
        <Text style={styles.errorMessage}>{error}</Text>
        <TouchableOpacity style={styles.retryButton} onPress={optimizeRoute}>
          <Text style={styles.retryButtonText}>Try Again</Text>
        </TouchableOpacity>
        <TouchableOpacity style={styles.backButton} onPress={() => navigation.goBack()}>
          <Text style={styles.backButtonText}>Go Back</Text>
        </TouchableOpacity>
      </SafeAreaView>
    );
  }

  if (!optimizedRoute) return null;

  const routeCoordinates = optimizedRoute.route_points.map((p) => ({
    latitude: p.coordinates.latitude,
    longitude: p.coordinates.longitude,
  }));

  return (
    <View style={styles.container}>
      {/* Map */}
      <MapView
        ref={mapRef}
        style={styles.map}
        provider={PROVIDER_DEFAULT}
        initialRegion={{
          latitude: startLocation.latitude,
          longitude: startLocation.longitude,
          latitudeDelta: 0.1,
          longitudeDelta: 0.1,
        }}
      >
        {/* Route line */}
        <Polyline
          coordinates={routeCoordinates}
          strokeColor="#1a73e8"
          strokeWidth={4}
        />

        {/* Markers */}
        {optimizedRoute.route_points.map((point, index) => (
          <Marker
            key={`marker-${index}`}
            coordinate={{
              latitude: point.coordinates.latitude,
              longitude: point.coordinates.longitude,
            }}
            title={index === 0 ? 'Start' : `Stop ${index}`}
            description={point.address}
            pinColor={getMarkerColor(index)}
            onPress={() => setSelectedPoint(index)}
          />
        ))}
      </MapView>

      {/* Header */}
      <SafeAreaView style={styles.header}>
        <TouchableOpacity
          style={styles.headerBackButton}
          onPress={() => navigation.goBack()}
        >
          <Text style={styles.headerBackText}>← Back</Text>
        </TouchableOpacity>
      </SafeAreaView>

      {/* Route Summary Panel */}
      <View style={styles.summaryPanel}>
        <View style={styles.summaryHeader}>
          <View>
            <Text style={styles.summaryTitle}>Optimized Route</Text>
            <Text style={styles.summarySubtitle}>
              {optimizedRoute.route_points.length - 1} stop{optimizedRoute.route_points.length !== 2 ? 's' : ''}
            </Text>
          </View>
          <View style={styles.summaryStats}>
            <View style={styles.statItem}>
              <Text style={styles.statValue}>
                {formatDistance(optimizedRoute.total_distance_km)}
              </Text>
              <Text style={styles.statLabel}>Distance</Text>
            </View>
            <View style={styles.statItem}>
              <Text style={styles.statValue}>
                {formatDuration(optimizedRoute.total_duration_minutes)}
              </Text>
              <Text style={styles.statLabel}>Duration</Text>
            </View>
          </View>
        </View>

        {/* Savings */}
        {optimizedRoute.optimization_savings && (
          <View style={styles.savingsContainer}>
            <Text style={styles.savingsText}>
              💡 Saved {formatDistance(optimizedRoute.optimization_savings.distance_saved_km || 0)} (
              {optimizedRoute.optimization_savings.distance_saved_percent || 0}%) vs unoptimized route
            </Text>
          </View>
        )}

        {/* Stop List */}
        <ScrollView style={styles.stopsList} showsVerticalScrollIndicator={false}>
          {optimizedRoute.route_points.map((point, index) => (
            <TouchableOpacity
              key={`stop-${index}`}
              style={[
                styles.stopItem,
                selectedPoint === index && styles.stopItemSelected,
              ]}
              onPress={() => {
                setSelectedPoint(index);
                mapRef.current?.animateToRegion({
                  latitude: point.coordinates.latitude,
                  longitude: point.coordinates.longitude,
                  latitudeDelta: 0.01,
                  longitudeDelta: 0.01,
                });
              }}
            >
              <View
                style={[
                  styles.stopMarker,
                  { backgroundColor: getMarkerColor(index) },
                ]}
              >
                <Text style={styles.stopMarkerText}>
                  {index === 0 ? '📍' : index}
                </Text>
              </View>
              <View style={styles.stopDetails}>
                <Text style={styles.stopLabel}>
                  {index === 0 ? 'Start' : `Stop ${index}`}
                </Text>
                <Text style={styles.stopAddress} numberOfLines={2}>
                  {point.address}
                </Text>
                {index > 0 && (
                  <Text style={styles.stopMeta}>
                    {formatDistance(point.distance_from_previous_km || 0)} •{' '}
                    {formatDuration(point.arrival_time_minutes || 0)} from start
                  </Text>
                )}
              </View>
            </TouchableOpacity>
          ))}
        </ScrollView>

        {/* Actions */}
        <View style={styles.actions}>
          <TouchableOpacity style={styles.openMapsButton} onPress={openInMaps}>
            <Text style={styles.openMapsButtonText}>🗺️ Open in Maps</Text>
          </TouchableOpacity>
        </View>
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
  },
  map: {
    flex: 1,
  },
  loadingContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: '#f5f5f5',
    padding: 20,
  },
  loadingText: {
    marginTop: 20,
    fontSize: 18,
    fontWeight: '600',
    color: '#333',
  },
  loadingSubtext: {
    marginTop: 8,
    fontSize: 14,
    color: '#666',
    textAlign: 'center',
  },
  errorContainer: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: '#f5f5f5',
    padding: 20,
  },
  errorIcon: {
    fontSize: 64,
    marginBottom: 20,
  },
  errorTitle: {
    fontSize: 22,
    fontWeight: 'bold',
    color: '#333',
    marginBottom: 12,
  },
  errorMessage: {
    fontSize: 16,
    color: '#666',
    textAlign: 'center',
    marginBottom: 24,
  },
  retryButton: {
    backgroundColor: '#1a73e8',
    paddingVertical: 14,
    paddingHorizontal: 32,
    borderRadius: 8,
    marginBottom: 12,
  },
  retryButtonText: {
    color: '#fff',
    fontSize: 16,
    fontWeight: '600',
  },
  backButton: {
    padding: 12,
  },
  backButtonText: {
    color: '#1a73e8',
    fontSize: 16,
  },
  header: {
    position: 'absolute',
    top: 0,
    left: 0,
    right: 0,
  },
  headerBackButton: {
    backgroundColor: '#fff',
    paddingVertical: 8,
    paddingHorizontal: 16,
    borderRadius: 20,
    margin: 16,
    alignSelf: 'flex-start',
    shadowColor: '#000',
    shadowOffset: { width: 0, height: 2 },
    shadowOpacity: 0.2,
    shadowRadius: 4,
    elevation: 3,
  },
  headerBackText: {
    color: '#1a73e8',
    fontSize: 16,
    fontWeight: '600',
  },
  summaryPanel: {
    position: 'absolute',
    bottom: 0,
    left: 0,
    right: 0,
    backgroundColor: '#fff',
    borderTopLeftRadius: 20,
    borderTopRightRadius: 20,
    maxHeight: '50%',
    shadowColor: '#000',
    shadowOffset: { width: 0, height: -2 },
    shadowOpacity: 0.1,
    shadowRadius: 8,
    elevation: 5,
  },
  summaryHeader: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    padding: 16,
    borderBottomWidth: 1,
    borderBottomColor: '#e0e0e0',
  },
  summaryTitle: {
    fontSize: 20,
    fontWeight: 'bold',
    color: '#333',
  },
  summarySubtitle: {
    fontSize: 14,
    color: '#666',
    marginTop: 2,
  },
  summaryStats: {
    flexDirection: 'row',
  },
  statItem: {
    marginLeft: 20,
    alignItems: 'center',
  },
  statValue: {
    fontSize: 18,
    fontWeight: 'bold',
    color: '#1a73e8',
  },
  statLabel: {
    fontSize: 12,
    color: '#666',
  },
  savingsContainer: {
    padding: 12,
    backgroundColor: '#e8f5e9',
  },
  savingsText: {
    fontSize: 14,
    color: '#2e7d32',
    textAlign: 'center',
  },
  stopsList: {
    maxHeight: 200,
  },
  stopItem: {
    flexDirection: 'row',
    padding: 12,
    borderBottomWidth: 1,
    borderBottomColor: '#f0f0f0',
  },
  stopItemSelected: {
    backgroundColor: '#e3f2fd',
  },
  stopMarker: {
    width: 36,
    height: 36,
    borderRadius: 18,
    justifyContent: 'center',
    alignItems: 'center',
    marginRight: 12,
  },
  stopMarkerText: {
    color: '#fff',
    fontSize: 14,
    fontWeight: 'bold',
  },
  stopDetails: {
    flex: 1,
  },
  stopLabel: {
    fontSize: 12,
    color: '#666',
    marginBottom: 2,
  },
  stopAddress: {
    fontSize: 14,
    color: '#333',
  },
  stopMeta: {
    fontSize: 12,
    color: '#999',
    marginTop: 4,
  },
  actions: {
    padding: 16,
    paddingBottom: 32,
    borderTopWidth: 1,
    borderTopColor: '#e0e0e0',
  },
  openMapsButton: {
    backgroundColor: '#1a73e8',
    padding: 16,
    borderRadius: 12,
    alignItems: 'center',
  },
  openMapsButtonText: {
    color: '#fff',
    fontSize: 18,
    fontWeight: 'bold',
  },
});
