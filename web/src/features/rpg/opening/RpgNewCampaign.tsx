import '../rpgStyles';
import '../RpgSessionLauncher.css';
import { RpgCreateCampaignWizard } from '../RpgCreateCampaignWizard';
import type { OpeningPageProps } from './openingPages';

export function RpgNewCampaign({ onBack, onEnterCampaign }: OpeningPageProps) {
  return (
    <div className="rpg-opening-page">
      <RpgCreateCampaignWizard onClose={onBack} onEnterCampaign={onEnterCampaign} />
    </div>
  );
}
