import React from 'react';
import { motion } from 'framer-motion';

export default function MarketShake() {
  const streamlitUrl = import.meta.env.VITE_MARKET_SHAKE_URL || 'http://localhost:8501';

  return (
    <div className="py-12">
      <div className="mx-auto w-full">
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.3 }}
        >
          <div className="flex items-center justify-between mb-4">
            <h1 className="text-2xl font-bold">Market Shake</h1>
            <p className="text-sm text-muted-foreground">
              Prototype module embedded from Streamlit
            </p>
          </div>

          <div
            className="bg-card border border-border rounded-xl overflow-hidden"
            style={{ height: 'calc(100vh - 180px)' }}
          >
            <iframe
              title="Market Shake Streamlit"
              src={streamlitUrl}
              className="w-full h-full"
              style={{ border: 'none' }}
            />
          </div>
        </motion.div>
      </div>
    </div>
  );
}
