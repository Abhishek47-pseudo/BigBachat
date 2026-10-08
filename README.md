# Smart Meter Energy Dashboard (PBL VII)

A full-stack application for monitoring smart electricity meters. It consists of a PostgreSQL database, an Express/Prisma backend, and a React Native (Expo) mobile application.

## Documentation
- [Design & Architecture](./design.md)
- [Features](./features.md)

## Prerequisites
- Node.js (v18+)
- Docker & Docker Compose
- Expo Go app on your physical mobile device (or an Android/iOS emulator)

## Getting Started

Follow these steps to run the complete stack locally.

### 1. Database Setup
Open a terminal in the root directory and start the PostgreSQL container:
```bash
docker-compose up -d
```

### 2. Backend Setup
Open a new terminal in the `backend` directory.

Install dependencies and sync the database schema:
```bash
cd backend
npm install
npx prisma db push
npx prisma generate
```

Generate synthetic mock data so the dashboard has data to display:
```bash
npm run generate-data
```

Start the backend development server:
```bash
npm run dev
```

### 3. Mobile App Setup
Open a third terminal in the `mobile` directory.

Install dependencies:
```bash
cd mobile
npm install
```

Start the Expo bundler:
```bash
npm start
```
*Note: If you are testing on a physical device, ensure your computer and phone are on the same Wi-Fi network. You may need to update the IP address inside `mobile/src/screens/Dashboard.js` to match your computer's local network IP.*

## Stack Overview
- **Database**: PostgreSQL
- **Backend**: Node.js, Express, TypeScript, Prisma ORM (`tsx` for execution)
- **Frontend**: React Native, Expo
