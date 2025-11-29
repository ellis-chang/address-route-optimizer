/**
 * API Service for communicating with the backend
 */

import axios, { AxiosInstance, AxiosError } from 'axios';

// Types
export interface Coordinates {
  latitude: number;
  longitude: number;
}

export interface ExtractedAddress {
  raw_text: string;
  parsed_address: string | null;
  confidence: number;
  confidence_level: 'high' | 'medium' | 'low';
  bounding_box: object | null;
}

export interface OCRResult {
  addresses: ExtractedAddress[];
  total_found: number;
  processing_time_ms: number;
  image_info: object;
  warnings: string[];
}

export interface GeocodedAddress {
  original_address: string;
  formatted_address: string;
  coordinates: Coordinates;
  confidence: number;
  place_id: string | null;
  address_components: object | null;
}

export interface RoutePoint {
  address: string;
  coordinates: Coordinates;
  order: number;
  arrival_time_minutes: number | null;
  distance_from_previous_km: number | null;
}

export interface RouteSegment {
  from_point: RoutePoint;
  to_point: RoutePoint;
  distance_km: number;
  duration_minutes: number;
  instructions: string[];
  geometry: string | null;
}

export interface OptimizedRoute {
  route_points: RoutePoint[];
  segments: RouteSegment[];
  total_distance_km: number;
  total_duration_minutes: number;
  optimization_savings: object | null;
  processing_time_ms: number;
}

export interface APIError {
  error: string;
  message: string;
  details: object | null;
}

// API Configuration
//const API_CONFIG = {
  // Change this to your deployed backend URL
//  baseURL: __DEV__ 
//    ? 'http://192.168.140.1:8000' 
//    : 'https://your-production-url.com',
//  timeout: 60000, // 60 seconds for OCR processing
//};
const API_CONFIG = {
  baseURL: 'http://10.0.0.134:8000',  // Use YOUR IP address from ipconfig
  timeout: 60000,
};

class APIService {
  private client: AxiosInstance;

  constructor() {
    this.client = axios.create({
      baseURL: API_CONFIG.baseURL,
      timeout: API_CONFIG.timeout,
      headers: {
        'Content-Type': 'application/json',
      },
    });

    // Response interceptor for error handling
    this.client.interceptors.response.use(
      (response) => response,
      (error: AxiosError<APIError>) => {
        if (error.response) {
          const apiError = error.response.data;
          throw new Error(apiError.message || 'An error occurred');
        } else if (error.request) {
          throw new Error('Network error. Please check your connection.');
        } else {
          throw new Error('Request failed. Please try again.');
        }
      }
    );
  }

  /**
   * Set the base URL (useful for switching between environments)
   */
  setBaseURL(url: string): void {
    this.client.defaults.baseURL = url;
  }

  /**
   * Health check
   */
  async healthCheck(): Promise<boolean> {
    try {
      const response = await this.client.get('/health');
      return response.data.status === 'healthy';
    } catch {
      return false;
    }
  }

  /**
   * Extract addresses from an image
   */
  async extractAddresses(
    imageUri: string,
    options: {
      preprocess?: boolean;
      detectOrientation?: boolean;
      language?: string;
    } = {}
  ): Promise<OCRResult> {
    const formData = new FormData();
    
    // Get file info from URI
    const uriParts = imageUri.split('.');
    const fileType = uriParts[uriParts.length - 1];
    
    formData.append('file', {
      uri: imageUri,
      name: `image.${fileType}`,
      type: `image/${fileType}`,
    } as any);
    
    formData.append('preprocess', String(options.preprocess ?? true));
    formData.append('detect_orientation', String(options.detectOrientation ?? true));
    formData.append('language', options.language ?? 'eng');

    const response = await this.client.post<OCRResult>(
      '/api/v1/ocr/extract',
      formData,
      {
        headers: {
          'Content-Type': 'multipart/form-data',
        },
      }
    );

    return response.data;
  }

  /**
   * Geocode a single address
   */
  async geocodeAddress(
    address: string,
    countryCode?: string
  ): Promise<GeocodedAddress> {
    const response = await this.client.post<GeocodedAddress>(
      '/api/v1/geocode/address',
      {
        address,
        country_code: countryCode,
      }
    );

    return response.data;
  }

  /**
   * Geocode multiple addresses
   */
  async batchGeocode(
    addresses: string[],
    countryCode?: string
  ): Promise<{
    geocoded_addresses: GeocodedAddress[];
    failed_addresses: { address: string; error: string }[];
    processing_time_ms: number;
  }> {
    const response = await this.client.post('/api/v1/geocode/batch', {
      addresses,
      country_code: countryCode,
    });

    return response.data;
  }

  /**
   * Optimize route
   */
  async optimizeRoute(
    startLocation: Coordinates,
    addresses: string[],
    options: {
      returnToStart?: boolean;
      optimizationMode?: 'fastest' | 'shortest';
    } = {}
  ): Promise<OptimizedRoute> {
    const response = await this.client.post<OptimizedRoute>(
      '/api/v1/route/optimize',
      {
        start_location: startLocation,
        addresses,
        return_to_start: options.returnToStart ?? false,
        optimization_mode: options.optimizationMode ?? 'fastest',
      }
    );

    return response.data;
  }

  /**
   * Calculate distance between two points
   */
  async calculateDistance(
    origin: Coordinates,
    destination: Coordinates
  ): Promise<{
    distance_km: number;
    duration_minutes: number;
  }> {
    const response = await this.client.post('/api/v1/route/distance', null, {
      params: {
        origin_lat: origin.latitude,
        origin_lon: origin.longitude,
        dest_lat: destination.latitude,
        dest_lon: destination.longitude,
      },
    });

    return response.data;
  }
}

// Export singleton instance
export const apiService = new APIService();
export default apiService;
