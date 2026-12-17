// Shapes of what the API returns (backend/app/services/...). Only the fields the frontend reads.

/** GET /api/auth/me — accounts.public() */
export type Me = {
  id: number;
  email: string;
  name: string;
  created_at: number;
  terms_accepted: boolean;
  voice_consent: boolean;
  is_admin: boolean;
};

/** GET /api/projects — projects.summary(), one per ad card */
export type AdSummary = {
  id: string;
  name: string;
  brand: string;
  created: number;
  done: boolean[];
  thumb: string;
  photo: string;
  video: string;
  status: string;
  ready: boolean;     // every voice and clip is made: it plays live and can be downloaded
  fresh: boolean;     // the last downloaded MP4 is still the ad as it is now
};

/** GET /api/config — read field by field by the screens that need them */
export type Config = Record<string, any>;
