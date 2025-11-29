# 📍 Address OCR & Route Optimization System

A full-stack delivery route optimization system that extracts addresses from images using OCR and calculates the most efficient delivery route using the Traveling Salesman Problem (TSP) algorithm.

![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)
![FastAPI](https://img.shields.io/badge/FastAPI-0.104+-green.svg)
![React Native](https://img.shields.io/badge/React%20Native-0.73+-61DAFB.svg)
![Docker](https://img.shields.io/badge/Docker-Ready-2496ED.svg)
![AWS](https://img.shields.io/badge/AWS-ECS%20Ready-FF9900.svg)

## 🌟 Features

- **OCR Address Extraction**: Extract up to 10 addresses from images (handwritten, printed, mixed)
- **Image Preprocessing**: Automatic orientation correction, noise reduction, contrast enhancement
- **Address Validation**: Parse and validate extracted addresses with confidence scores
- **Route Optimization**: Solve TSP variant for optimal delivery routes
- **Real-time GPS Integration**: Get current location and optimize routes from your position
- **Cross-platform Mobile App**: React Native app for iOS and Android
- **Cloud-Ready Deployment**: Docker containers with AWS ECS/ECR configurations

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Mobile App (React Native)                 │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────────────┐ │
│  │  Camera  │  │   GPS    │  │  Image   │  │   Route Display  │ │
│  │  Capture │  │ Location │  │  Upload  │  │   & Navigation   │ │
│  └──────────┘  └──────────┘  └──────────┘  └──────────────────┘ │
└─────────────────────────────┬───────────────────────────────────┘
                              │ REST API
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                     Backend (FastAPI + Docker)                   │
│  ┌──────────────┐  ┌──────────────┐  ┌────────────────────────┐ │
│  │     OCR      │  │   Address    │  │    Route Optimizer     │ │
│  │  Processing  │  │   Parsing    │  │   (TSP Algorithm)      │ │
│  │  (Tesseract) │  │  & Validation│  │   + OSRM Integration   │ │
│  └──────────────┘  └──────────────┘  └────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      External Services                           │
│  ┌──────────────────────┐  ┌──────────────────────────────────┐ │
│  │   OpenStreetMap      │  │           OSRM                   │ │
│  │   Nominatim          │  │   (Open Source Routing Machine)  │ │
│  │   (Geocoding)        │  │   (Route Optimization)           │ │
│  └──────────────────────┘  └──────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────────┘
```

## 📁 Project Structure

```
address-route-optimizer/
├── backend/                    # FastAPI Backend
│   ├── app/
│   │   ├── api/               # API routes
│   │   ├── core/              # Configuration
│   │   ├── services/          # Business logic
│   │   │   ├── ocr/          # OCR processing
│   │   │   ├── geocoding/    # Address geocoding
│   │   │   └── routing/      # Route optimization
│   │   ├── models/           # Pydantic models
│   │   └── utils/            # Utilities
│   ├── tests/                # Unit tests
│   ├── Dockerfile
│   └── requirements.txt
├── mobile/                    # React Native App
│   ├── src/
│   │   ├── components/       # UI components
│   │   ├── screens/          # App screens
│   │   ├── services/         # API services
│   │   └── utils/            # Utilities
│   ├── App.tsx
│   └── package.json
├── infrastructure/            # DevOps & Cloud
│   ├── docker/
│   ├── terraform/            # AWS Infrastructure
│   └── k8s/                  # Kubernetes configs
├── .github/
│   └── workflows/            # CI/CD pipelines
├── docker-compose.yml
└── README.md
```

## 🚀 Quick Start

### Prerequisites

- Python 3.11+
- Node.js 18+
- Docker & Docker Compose
- Tesseract OCR installed locally (for development)

### Backend Setup

```bash
# Navigate to backend
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Install Tesseract OCR
# Ubuntu/Debian: sudo apt-get install tesseract-ocr
# macOS: brew install tesseract
# Windows: Download from GitHub releases

# Run the server
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

### Mobile App Setup

```bash
# Navigate to mobile app
cd mobile

# Install dependencies
npm install

# Start Expo development server
npx expo start

# Run on iOS simulator
npx expo run:ios

# Run on Android emulator
npx expo run:android
```

### Docker Deployment

```bash
# Build and run all services
docker-compose up --build

# Run in detached mode
docker-compose up -d

# View logs
docker-compose logs -f
```

## 📱 API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/v1/ocr/extract` | POST | Extract addresses from uploaded image |
| `/api/v1/ocr/batch` | POST | Process multiple images |
| `/api/v1/geocode/address` | POST | Geocode a single address |
| `/api/v1/geocode/batch` | POST | Geocode multiple addresses |
| `/api/v1/route/optimize` | POST | Calculate optimal route |
| `/api/v1/route/directions` | POST | Get turn-by-turn directions |
| `/health` | GET | Health check endpoint |

## 🔧 Configuration

### Environment Variables

```env
# Backend
TESSERACT_PATH=/usr/bin/tesseract
NOMINATIM_URL=https://nominatim.openstreetmap.org
OSRM_URL=http://router.project-osrm.org
MAX_ADDRESSES=10
OCR_CONFIDENCE_THRESHOLD=0.6

# AWS (for deployment)
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=your_access_key
AWS_SECRET_ACCESS_KEY=your_secret_key
ECR_REPOSITORY=address-route-optimizer
```

## 🧪 Testing

```bash
# Backend tests
cd backend
pytest tests/ -v --cov=app

# Mobile tests
cd mobile
npm test
```

## 📊 Performance Metrics

- **OCR Accuracy**: ~85-95% for printed text, ~70-85% for handwritten
- **Route Optimization**: Handles up to 10 addresses in <2 seconds
- **API Response Time**: <500ms for single image processing

## 🚢 AWS Deployment

See [infrastructure/terraform/README.md](infrastructure/terraform/README.md) for detailed AWS deployment instructions using:

- **ECS Fargate**: Serverless container deployment
- **ECR**: Container registry
- **ALB**: Application Load Balancer
- **CloudWatch**: Logging and monitoring

## 📄 License

MIT License - see [LICENSE](LICENSE) for details.

## 👤 Author

Ellis - Boston University CS Graduate Student

---

*Built as part of CS699 Extra Credit Project*
