import { createClient } from '@supabase/supabase-js';

const SUPABASE_URL = 'https://butdzbryxkxhuhkfszxe.supabase.co';
const SUPABASE_ANON_KEY = 'sb_publishable_DzY2zu8uko6lKIr3GQPCgw_MD0EaWYX';

export const supabase = createClient(SUPABASE_URL, SUPABASE_ANON_KEY);
