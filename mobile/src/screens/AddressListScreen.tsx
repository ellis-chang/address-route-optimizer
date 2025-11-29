/**
 * Address List Screen - Review and select extracted addresses
 */

import React, { useState, useEffect } from 'react';
import {
  View,
  Text,
  StyleSheet,
  TouchableOpacity,
  FlatList,
  Alert,
  TextInput,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useNavigation, useRoute, RouteProp } from '@react-navigation/native';
import { NativeStackNavigationProp } from '@react-navigation/native-stack';
import * as Location from 'expo-location';

import { OCRResult, Coordinates } from '../services';

type RootStackParamList = {
  Home: undefined;
  Camera: undefined;
  AddressList: { ocrResult: OCRResult; imageUri: string };
  Route: { addresses: string[]; startLocation: Coordinates };
};

type AddressListRouteProp = RouteProp<RootStackParamList, 'AddressList'>;
type AddressListNavigationProp = NativeStackNavigationProp<RootStackParamList, 'AddressList'>;

interface AddressItem {
  id: string;
  text: string;
  confidence: number;
  confidenceLevel: 'high' | 'medium' | 'low';
  selected: boolean;
}

export default function AddressListScreen() {
  const navigation = useNavigation<AddressListNavigationProp>();
  const route = useRoute<AddressListRouteProp>();
  const { ocrResult } = route.params;

  const [addresses, setAddresses] = useState<AddressItem[]>([]);
  const [newAddress, setNewAddress] = useState('');
  const [showAddForm, setShowAddForm] = useState(false);

  useEffect(() => {
    // Convert OCR results to address items
    const items: AddressItem[] = ocrResult.addresses.map((addr, index) => ({
      id: `ocr-${index}`,
      text: addr.parsed_address || addr.raw_text,
      confidence: addr.confidence,
      confidenceLevel: addr.confidence_level,
      selected: addr.confidence >= 0.6, // Auto-select high confidence
    }));
    setAddresses(items);
  }, [ocrResult]);

  const toggleAddress = (id: string) => {
    setAddresses((prev) =>
      prev.map((addr) =>
        addr.id === id ? { ...addr, selected: !addr.selected } : addr
      )
    );
  };

  const addManualAddress = () => {
    if (!newAddress.trim()) return;

    const newItem: AddressItem = {
      id: `manual-${Date.now()}`,
      text: newAddress.trim(),
      confidence: 1.0,
      confidenceLevel: 'high',
      selected: true,
    };

    setAddresses((prev) => [...prev, newItem]);
    setNewAddress('');
    setShowAddForm(false);
  };

  const removeAddress = (id: string) => {
    setAddresses((prev) => prev.filter((addr) => addr.id !== id));
  };

  const getSelectedAddresses = () => {
    return addresses.filter((addr) => addr.selected).map((addr) => addr.text);
  };

  const handleOptimizeRoute = async () => {
    const selected = getSelectedAddresses();

    if (selected.length === 0) {
      Alert.alert('No Addresses Selected', 'Please select at least one address to optimize the route.');
      return;
    }

    if (selected.length > 10) {
      Alert.alert('Too Many Addresses', 'Please select a maximum of 10 addresses.');
      return;
    }

    // Get current location
    try {
      const { status } = await Location.requestForegroundPermissionsAsync();
      
      if (status !== 'granted') {
        Alert.alert('Location Required', 'Location permission is needed to optimize routes.');
        return;
      }

      const location = await Location.getCurrentPositionAsync({
        accuracy: Location.Accuracy.Balanced,
      });

      const startLocation: Coordinates = {
        latitude: location.coords.latitude,
        longitude: location.coords.longitude,
      };

      navigation.navigate('Route', {
        addresses: selected,
        startLocation,
      });
    } catch (error) {
      console.error('Location error:', error);
      Alert.alert('Error', 'Failed to get your location. Please try again.');
    }
  };

  const getConfidenceColor = (level: string) => {
    switch (level) {
      case 'high':
        return '#4caf50';
      case 'medium':
        return '#ff9800';
      case 'low':
        return '#f44336';
      default:
        return '#9e9e9e';
    }
  };

  const renderAddressItem = ({ item }: { item: AddressItem }) => (
    <TouchableOpacity
      style={[styles.addressItem, item.selected && styles.addressItemSelected]}
      onPress={() => toggleAddress(item.id)}
      onLongPress={() =>
        Alert.alert('Remove Address', `Remove "${item.text}"?`, [
          { text: 'Cancel', style: 'cancel' },
          { text: 'Remove', style: 'destructive', onPress: () => removeAddress(item.id) },
        ])
      }
    >
      <View style={styles.addressContent}>
        <View style={styles.checkbox}>
          {item.selected && <Text style={styles.checkmark}>✓</Text>}
        </View>
        <View style={styles.addressTextContainer}>
          <Text style={styles.addressText}>{item.text}</Text>
          <View style={styles.confidenceContainer}>
            <View
              style={[
                styles.confidenceDot,
                { backgroundColor: getConfidenceColor(item.confidenceLevel) },
              ]}
            />
            <Text style={styles.confidenceText}>
              {Math.round(item.confidence * 100)}% confidence
            </Text>
          </View>
        </View>
      </View>
    </TouchableOpacity>
  );

  const selectedCount = addresses.filter((a) => a.selected).length;

  return (
    <SafeAreaView style={styles.container}>
      {/* Header */}
      <View style={styles.header}>
        <TouchableOpacity onPress={() => navigation.goBack()}>
          <Text style={styles.backButton}>← Back</Text>
        </TouchableOpacity>
        <Text style={styles.headerTitle}>Extracted Addresses</Text>
        <View style={styles.placeholder} />
      </View>

      {/* Summary */}
      <View style={styles.summary}>
        <Text style={styles.summaryText}>
          Found {ocrResult.total_found} address{ocrResult.total_found !== 1 ? 'es' : ''} •{' '}
          {selectedCount} selected
        </Text>
        <Text style={styles.processingTime}>
          Processed in {ocrResult.processing_time_ms.toFixed(0)}ms
        </Text>
      </View>

      {/* Warnings */}
      {ocrResult.warnings.length > 0 && (
        <View style={styles.warningsContainer}>
          {ocrResult.warnings.map((warning, index) => (
            <Text key={index} style={styles.warningText}>
              ⚠️ {warning}
            </Text>
          ))}
        </View>
      )}

      {/* Address List */}
      <FlatList
        data={addresses}
        renderItem={renderAddressItem}
        keyExtractor={(item) => item.id}
        contentContainerStyle={styles.listContent}
        ListEmptyComponent={
          <View style={styles.emptyContainer}>
            <Text style={styles.emptyText}>No addresses found</Text>
          </View>
        }
      />

      {/* Add Address Form */}
      {showAddForm ? (
        <View style={styles.addFormContainer}>
          <TextInput
            style={styles.addInput}
            placeholder="Enter address manually..."
            value={newAddress}
            onChangeText={setNewAddress}
            onSubmitEditing={addManualAddress}
            autoFocus
          />
          <View style={styles.addFormButtons}>
            <TouchableOpacity
              style={styles.cancelButton}
              onPress={() => setShowAddForm(false)}
            >
              <Text style={styles.cancelButtonText}>Cancel</Text>
            </TouchableOpacity>
            <TouchableOpacity style={styles.addButton} onPress={addManualAddress}>
              <Text style={styles.addButtonText}>Add</Text>
            </TouchableOpacity>
          </View>
        </View>
      ) : (
        <TouchableOpacity
          style={styles.addAddressButton}
          onPress={() => setShowAddForm(true)}
        >
          <Text style={styles.addAddressButtonText}>+ Add Address Manually</Text>
        </TouchableOpacity>
      )}

      {/* Optimize Button */}
      <View style={styles.footer}>
        <TouchableOpacity
          style={[styles.optimizeButton, selectedCount === 0 && styles.optimizeButtonDisabled]}
          onPress={handleOptimizeRoute}
          disabled={selectedCount === 0}
        >
          <Text style={styles.optimizeButtonText}>
            🗺️ Optimize Route ({selectedCount} address{selectedCount !== 1 ? 'es' : ''})
          </Text>
        </TouchableOpacity>
      </View>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor: '#f5f5f5',
  },
  header: {
    flexDirection: 'row',
    justifyContent: 'space-between',
    alignItems: 'center',
    padding: 16,
    backgroundColor: '#fff',
    borderBottomWidth: 1,
    borderBottomColor: '#e0e0e0',
  },
  backButton: {
    color: '#1a73e8',
    fontSize: 16,
    fontWeight: '600',
  },
  headerTitle: {
    fontSize: 18,
    fontWeight: 'bold',
    color: '#333',
  },
  placeholder: {
    width: 60,
  },
  summary: {
    padding: 16,
    backgroundColor: '#e3f2fd',
  },
  summaryText: {
    fontSize: 16,
    fontWeight: '600',
    color: '#1a73e8',
  },
  processingTime: {
    fontSize: 12,
    color: '#666',
    marginTop: 4,
  },
  warningsContainer: {
    padding: 12,
    backgroundColor: '#fff3e0',
  },
  warningText: {
    fontSize: 14,
    color: '#e65100',
  },
  listContent: {
    padding: 16,
  },
  addressItem: {
    backgroundColor: '#fff',
    borderRadius: 12,
    marginBottom: 12,
    padding: 16,
    borderWidth: 2,
    borderColor: 'transparent',
  },
  addressItemSelected: {
    borderColor: '#1a73e8',
    backgroundColor: '#e3f2fd',
  },
  addressContent: {
    flexDirection: 'row',
    alignItems: 'flex-start',
  },
  checkbox: {
    width: 24,
    height: 24,
    borderRadius: 6,
    borderWidth: 2,
    borderColor: '#1a73e8',
    marginRight: 12,
    justifyContent: 'center',
    alignItems: 'center',
  },
  checkmark: {
    color: '#1a73e8',
    fontSize: 16,
    fontWeight: 'bold',
  },
  addressTextContainer: {
    flex: 1,
  },
  addressText: {
    fontSize: 16,
    color: '#333',
    lineHeight: 22,
  },
  confidenceContainer: {
    flexDirection: 'row',
    alignItems: 'center',
    marginTop: 8,
  },
  confidenceDot: {
    width: 8,
    height: 8,
    borderRadius: 4,
    marginRight: 6,
  },
  confidenceText: {
    fontSize: 12,
    color: '#666',
  },
  emptyContainer: {
    padding: 40,
    alignItems: 'center',
  },
  emptyText: {
    fontSize: 16,
    color: '#666',
  },
  addFormContainer: {
    padding: 16,
    backgroundColor: '#fff',
    borderTopWidth: 1,
    borderTopColor: '#e0e0e0',
  },
  addInput: {
    borderWidth: 1,
    borderColor: '#e0e0e0',
    borderRadius: 8,
    padding: 12,
    fontSize: 16,
    marginBottom: 12,
  },
  addFormButtons: {
    flexDirection: 'row',
    justifyContent: 'flex-end',
  },
  cancelButton: {
    padding: 12,
    marginRight: 8,
  },
  cancelButtonText: {
    color: '#666',
    fontSize: 16,
  },
  addButton: {
    backgroundColor: '#1a73e8',
    paddingVertical: 12,
    paddingHorizontal: 24,
    borderRadius: 8,
  },
  addButtonText: {
    color: '#fff',
    fontSize: 16,
    fontWeight: '600',
  },
  addAddressButton: {
    padding: 16,
    backgroundColor: '#fff',
    borderTopWidth: 1,
    borderTopColor: '#e0e0e0',
    alignItems: 'center',
  },
  addAddressButtonText: {
    color: '#1a73e8',
    fontSize: 16,
    fontWeight: '600',
  },
  footer: {
    padding: 16,
    backgroundColor: '#fff',
    borderTopWidth: 1,
    borderTopColor: '#e0e0e0',
  },
  optimizeButton: {
    backgroundColor: '#1a73e8',
    padding: 16,
    borderRadius: 12,
    alignItems: 'center',
  },
  optimizeButtonDisabled: {
    backgroundColor: '#bdbdbd',
  },
  optimizeButtonText: {
    color: '#fff',
    fontSize: 18,
    fontWeight: 'bold',
  },
});
