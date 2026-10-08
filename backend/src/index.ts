import express from 'express';
import cors from 'cors';
import dotenv from 'dotenv';
import { PrismaClient } from '@prisma/client';

dotenv.config();

const app = express();
const prisma = new PrismaClient();
const port = process.env.PORT || 3000;

app.use(cors());
app.use(express.json());

// Get meter details
app.get('/api/meters/:id', async (req, res) => {
  try {
    const { id } = req.params;
    const meter = await prisma.meter.findUnique({
      where: { id },
      include: {
        instantaneousReadings: {
          orderBy: { timestamp: 'desc' },
          take: 1
        },
        cumulativeReadings: {
          orderBy: { timestamp: 'desc' },
          take: 1
        }
      }
    });

    if (!meter) {
      return res.status(404).json({ error: 'Meter not found' });
    }

    res.json(meter);
  } catch (error) {
    res.status(500).json({ error: 'Internal server error' });
  }
});

// Get interval data for charts
app.get('/api/meters/:id/intervals', async (req, res) => {
  try {
    const { id } = req.params;
    const intervals = await prisma.intervalData.findMany({
      where: { meter_id: id },
      orderBy: { timestamp: 'desc' },
      take: 24 // last 24 intervals (6 hours of 15-min data)
    });
    
    // Reverse to send chronologically
    res.json(intervals.reverse());
  } catch (error) {
    res.status(500).json({ error: 'Internal server error' });
  }
});

// Ingest a batch of simulated smart meter readings (from backend/smart_meter)
app.post('/api/readings', async (req, res) => {
  try {
    const batch = Array.isArray(req.body) ? req.body : [req.body];
    for (const r of batch) {
      const ts = new Date(r.timestamp);
      const down = r.kwh === null || r.kwh === undefined;
      await prisma.meter.upsert({
        where: { id: r.meter_id },
        update: { status: down ? 'OFFLINE' : r.anomaly ? 'WARNING' : 'ONLINE', last_updated: ts },
        create: { id: r.meter_id, status: 'ONLINE', last_updated: ts, zip_code: '281001', timezone: 'Asia/Kolkata' },
      });
      if (!down) {
        const kwh: number = r.kwh;
        const last = await prisma.cumulativeReading.findFirst({
          where: { meter_id: r.meter_id }, orderBy: { timestamp: 'desc' },
        });
        const voltage = 230 + (Math.random() - 0.5) * 6;
        const pf = 0.95;
        await prisma.intervalData.create({
          data: { meter_id: r.meter_id, timestamp: ts, consumption_kwh: kwh, peak_demand_kw: kwh * 1.15, forecast_kwh: r.forecast ?? null },
        });
        await prisma.instantaneousReading.create({
          data: {
            meter_id: r.meter_id, timestamp: ts, active_power_kw: kwh,
            reactive_power_kvar: kwh * Math.tan(Math.acos(pf)), voltage_v: voltage,
            current_a: (kwh * 1000) / (voltage * pf), frequency_hz: 50 + (Math.random() - 0.5) * 0.1,
          },
        });
        await prisma.cumulativeReading.create({
          data: {
            meter_id: r.meter_id, timestamp: ts,
            total_active_energy_kwh: (last?.total_active_energy_kwh ?? 0) + kwh,
            total_reactive_energy_kvarh: (last?.total_reactive_energy_kvarh ?? 0) + kwh * 0.33,
          },
        });
      }
      if (r.anomaly) {
        await prisma.alert.create({
          data: { meter_id: r.meter_id, timestamp: ts, type: r.reason ?? 'anomaly', kwh: r.kwh ?? null, forecast: r.forecast ?? null },
        });
      }
    }
    res.json({ ingested: batch.length });
  } catch (error) {
    console.error(error);
    res.status(500).json({ error: 'Internal server error' });
  }
});

// List meters with current status
app.get('/api/meters', async (_req, res) => {
  try {
    res.json(await prisma.meter.findMany({ orderBy: { id: 'asc' } }));
  } catch (error) {
    res.status(500).json({ error: 'Internal server error' });
  }
});

// Anomaly / outage alerts for a meter (or all meters via /api/alerts)
app.get('/api/alerts', async (req, res) => {
  try {
    const meter_id = req.query.meter_id as string | undefined;
    res.json(await prisma.alert.findMany({
      where: meter_id ? { meter_id } : {}, orderBy: { timestamp: 'desc' }, take: 50,
    }));
  } catch (error) {
    res.status(500).json({ error: 'Internal server error' });
  }
});

// Mock Chatbot Endpoint
app.post('/api/chat', async (req, res) => {
  try {
    const { message, meterId } = req.body;
    
    // Provide a mocked but context-aware response
    let reply = "Hello! I am your Sustainability Advisor. How can I help you today?";
    
    if (message.toLowerCase().includes('demand') || message.toLowerCase().includes('usage')) {
      reply = "Based on your recent 15-minute intervals, your demand peaked around 2.85 kW. I recommend shifting high-energy appliances to off-peak hours to improve sustainability and reduce costs.";
    } else if (message.toLowerCase().includes('voltage')) {
      reply = "Your voltage levels are stable at around 230.2V, which is within the safe operational limits.";
    }

    // Simulate network delay for realism
    setTimeout(() => {
      res.json({ reply });
    }, 1000);
    
  } catch (error) {
    res.status(500).json({ error: 'Internal server error' });
  }
});

app.listen(port, () => {
  console.log(`Server is running on http://localhost:${port}`);
});
