/** What a song should sound like besides its words: a style Omnix has learnt, or a recording of the library. */
export interface SoundChoice { trainedStyle: string; likeVersion: string; likeTitle: string }

export const noSound: SoundChoice = { trainedStyle: '', likeVersion: '', likeTitle: '' };

export const soundInputs = (sound: SoundChoice) => ({ trained_style: sound.trainedStyle, sounds_like: sound.likeVersion });
