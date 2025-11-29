# 📱 Address Route Optimizer - Mobile App

React Native mobile application for capturing address images and viewing optimized delivery routes.

## Features

- 📷 **Camera Integration**: Capture images of addresses (handwritten, printed, labels)
- 🖼️ **Gallery Selection**: Select images from photo library
- 🔍 **OCR Processing**: Extract addresses using backend OCR service
- ✅ **Address Review**: Review, edit, and select extracted addresses
- 🗺️ **Route Optimization**: View optimized delivery routes on map
- 📍 **GPS Integration**: Use current location as route starting point
- 🧭 **Navigation**: Open routes in native Maps app

## Screenshots

```
[Home Screen]     [Camera]        [Address List]    [Route Map]
┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐
│             │  │             │  │ ☑ 123 Main │  │    🗺️       │
│  📷 Capture │  │   [Camera]  │  │ ☑ 456 Oak  │  │   📍──📍    │
│  Addresses  │  │   [Frame]   │  │ ☐ 789 Pine │  │     \  |    │
│             │  │             │  │             │  │      📍     │
│  🗺️ Demo    │  │  [Capture]  │  │ [Optimize] │  │             │
└─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘
```

## Prerequisites

- Node.js 18+
- Expo CLI (`npm install -g expo-cli`)
- iOS Simulator (Mac) or Android Emulator
- Expo Go app on physical device (for testing)

## Installation

```bash
# Navigate to mobile directory
cd mobile

# Install dependencies
npm install

# Start Expo development server
npx expo start
```

## Running the App

### Development (Expo Go)

1. Start the development server:
   ```bash
   npx expo start
   ```

2. Scan the QR code with:
   - iOS: Camera app
   - Android: Expo Go app

### iOS Simulator

```bash
npx expo run:ios
```

### Android Emulator

```bash
npx expo run:android
```

## Configuration

### Backend API URL

Update the API URL in `src/services/api.ts`:

```typescript
const API_CONFIG = {
  baseURL: __DEV__ 
    ? 'http://localhost:8000'  // Development
    : 'https://your-production-url.com',  // Production
  // ...
};
```

For physical device testing with local backend:
- Use your computer's local IP address (e.g., `http://192.168.1.100:8000`)
- Ensure both devices are on the same network

### Maps Configuration

For Android, add your Google Maps API key in `app.json`:

```json
{
  "expo": {
    "android": {
      "config": {
        "googleMaps": {
          "apiKey": "YOUR_GOOGLE_MAPS_API_KEY"
        }
      }
    }
  }
}
```

## Project Structure

```
mobile/
├── App.tsx                 # Main entry point
├── app.json               # Expo configuration
├── package.json
├── tsconfig.json
└── src/
    ├── navigation/
    │   └── AppNavigator.tsx   # Navigation configuration
    ├── screens/
    │   ├── HomeScreen.tsx     # Main menu
    │   ├── CameraScreen.tsx   # Camera/image capture
    │   ├── AddressListScreen.tsx  # Address review
    │   └── RouteScreen.tsx    # Map and route display
    └── services/
        └── api.ts             # Backend API client
```

## Screens

### Home Screen
- Status indicators (API connection, GPS)
- Quick actions: Capture, Demo mode

### Camera Screen
- Camera preview with guide frame
- Take photo or select from gallery
- Image preview before processing

### Address List Screen
- View extracted addresses with confidence scores
- Select/deselect addresses
- Add addresses manually
- Trigger route optimization

### Route Screen
- Interactive map with route
- Ordered list of stops
- Distance and duration summary
- Open in native Maps app

## API Integration

The app communicates with the backend via REST API:

| Endpoint | Purpose |
|----------|---------|
| `POST /api/v1/ocr/extract` | Extract addresses from image |
| `POST /api/v1/geocode/batch` | Convert addresses to coordinates |
| `POST /api/v1/route/optimize` | Calculate optimal route |

## Building for Production

### Build with EAS

```bash
# Install EAS CLI
npm install -g eas-cli

# Login to Expo
eas login

# Build for iOS
eas build --platform ios

# Build for Android
eas build --platform android
```

### Local Build

```bash
# iOS (requires Mac with Xcode)
npx expo run:ios --configuration Release

# Android
npx expo run:android --variant release
```

## Permissions

The app requires the following permissions:

- **Camera**: To capture images of addresses
- **Photo Library**: To select images from gallery
- **Location**: To get current position for route starting point

## Troubleshooting

### Camera not working in simulator
iOS Simulator doesn't support camera. Use a physical device or test with gallery selection.

### API connection errors
1. Ensure backend is running
2. Check API URL configuration
3. Verify network connectivity
4. For physical device: use computer's IP address, not `localhost`

### Map not showing
1. Check Google Maps API key (Android)
2. Ensure location permissions are granted
3. Check internet connectivity

## Testing

```bash
# Run tests
npm test

# Run tests with coverage
npm test -- --coverage
```

## License

MIT
