import { PrismaClient } from '@prisma/client';

const prisma = new PrismaClient();

const generateData = async () => {
  console.log("Starting synthetic data generation...");

  const meterId = "MTR-982314-X";

  // 1. Create Meter
  await prisma.meter.upsert({
    where: { id: meterId },
    update: {
      status: "ONLINE",
      last_updated: new Date()
    },
    create: {
      id: meterId,
      status: "ONLINE",
      last_updated: new Date(),
      zip_code: "411001",
      timezone: "Asia/Kolkata"
    }
  });

  console.log("Meter created/updated.");

  // 2. Create Instantaneous Reading
  await prisma.instantaneousReading.create({
    data: {
      meter_id: meterId,
      active_power_kw: 2.45 + (Math.random() * 0.5 - 0.25), // vary slightly
      reactive_power_kvar: 0.31 + (Math.random() * 0.1 - 0.05),
      voltage_v: 230.2 + (Math.random() * 2 - 1),
      current_a: 10.6 + (Math.random() * 1 - 0.5),
      frequency_hz: 50.02 + (Math.random() * 0.1 - 0.05),
    }
  });

  // 3. Create Cumulative Reading
  await prisma.cumulativeReading.create({
    data: {
      meter_id: meterId,
      total_active_energy_kwh: 14250.85,
      total_reactive_energy_kvarh: 1820.40,
    }
  });

  // 4. Create Interval Data (Historical)
  const now = new Date();
  for (let i = 0; i < 10; i++) {
    const timestamp = new Date(now.getTime() - (i * 15 * 60000));
    await prisma.intervalData.create({
      data: {
        meter_id: meterId,
        timestamp,
        consumption_kwh: 0.5 + Math.random() * 0.3,
        peak_demand_kw: 2.0 + Math.random() * 1.5,
      }
    });
  }

  console.log("Data generation complete.");
};

generateData()
  .catch(e => {
    console.error(e);
    process.exit(1);
  })
  .finally(async () => {
    await prisma.$disconnect();
  });
