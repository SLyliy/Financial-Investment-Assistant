import React from 'react';

const MarketShakePlaceholder = () => {
  return (
    <div className="bg-card border border-border rounded-xl overflow-hidden flex flex-col h-[320px]">
      <div className="px-4 py-3 border-b border-border bg-muted/30">
        <h3 className="text-sm font-semibold text-foreground">Market Shake</h3>
      </div>
      <div className="flex-1 p-4 flex flex-col justify-center items-center text-center">
        <div className="text-xs uppercase tracking-wide text-muted-foreground mb-2">
          Module pending
        </div>
        <p className="text-sm text-foreground font-medium">
          Waiting for Emre’s market shake module to integrate here.
        </p>
        <p className="text-xs text-muted-foreground mt-2">
          This card will surface volatility spikes and sudden market moves.
        </p>
      </div>
    </div>
  );
};

export default MarketShakePlaceholder;
