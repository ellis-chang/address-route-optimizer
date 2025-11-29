/**
 * Navigation configuration
 */

import React from 'react';
import { NavigationContainer } from '@react-navigation/native';
import { createNativeStackNavigator } from '@react-navigation/native-stack';

import {
  HomeScreen,
  CameraScreen,
  AddressListScreen,
  RouteScreen,
} from '../screens';
import { Coordinates, OCRResult } from '../services';

// Define navigation types
export type RootStackParamList = {
  Home: undefined;
  Camera: undefined;
  AddressList: { ocrResult: OCRResult; imageUri: string };
  Route: { addresses: string[]; startLocation: Coordinates };
};

const Stack = createNativeStackNavigator<RootStackParamList>();

export default function AppNavigator() {
  return (
    <NavigationContainer>
      <Stack.Navigator
        initialRouteName="Home"
        screenOptions={{
          headerShown: false,
          animation: 'slide_from_right',
        }}
      >
        <Stack.Screen name="Home" component={HomeScreen} />
        <Stack.Screen 
          name="Camera" 
          component={CameraScreen}
          options={{
            animation: 'slide_from_bottom',
          }}
        />
        <Stack.Screen name="AddressList" component={AddressListScreen} />
        <Stack.Screen name="Route" component={RouteScreen} />
      </Stack.Navigator>
    </NavigationContainer>
  );
}
