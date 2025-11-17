# CSPM Dashboard

React/Next.js dashboard for the Cloud Security Posture Management platform.

## Features

- **Security Score Visualization**: Real-time security posture overview
- **Findings Management**: Browse and manage security findings
- **Compliance Reports**: View compliance status across frameworks
- **Multi-Cloud Support**: Unified view of AWS, Azure, and GCP
- **Trend Analysis**: Track security improvements over time

## Getting Started

### Prerequisites
- Node.js 16+
- npm or yarn

### Installation

```bash
npm install
```

### Development

```bash
npm run dev
```

Open [http://localhost:3000](http://localhost:3000) to view the dashboard.

### Build for Production

```bash
npm run build
npm start
```

## Key Components

- `/src/components/Dashboard.tsx` - Main dashboard with security score
- `/src/components/FindingsList.tsx` - Findings table with filters
- `/src/components/SecurityScore.tsx` - Security score visualization
- `/src/components/ComplianceView.tsx` - Compliance framework status
- `/src/pages/api/*` - API integration with backend

## Configuration

Create `.env.local` file:

```env
NEXT_PUBLIC_API_URL=http://localhost:8000/api/v1
NEXT_PUBLIC_APP_NAME=CSPM Platform
```

## Architecture

The dashboard uses:
- **Next.js** for server-side rendering and routing
- **React** for UI components
- **Tailwind CSS** for styling
- **Recharts** for data visualization
- **Axios** for API communication

## API Integration

All API calls are made through `/src/services/api.ts` which handles:
- Authentication
- Error handling
- Response transformation
- Request retries
