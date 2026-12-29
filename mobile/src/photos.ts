import * as Picker from 'expo-image-picker';
import { ImageManipulator, SaveFormat } from 'expo-image-manipulator';
import type { Photo } from './api';

// Preserve small care symbols while keeping uploads reasonably sized.
const MAX_SIDE = 1600;
export async function choosePhoto(camera: boolean): Promise<Photo | null> {
  if (camera) {
    const permission = await Picker.requestCameraPermissionsAsync();
    if (!permission.granted) throw new Error('Camera permission is required. Enable it in your phone settings.');
  }
  const options: Picker.ImagePickerOptions = { mediaTypes: ['images'], allowsEditing: false, quality: 0.85, exif: false };
  const selection = camera ? await Picker.launchCameraAsync(options) : await Picker.launchImageLibraryAsync(options);
  if (selection.canceled) return null;
  const asset = selection.assets[0];
  const context = ImageManipulator.manipulate(asset.uri);
  if (Math.max(asset.width, asset.height) > MAX_SIDE) {
    context.resize(asset.width >= asset.height ? { width: MAX_SIDE } : { height: MAX_SIDE });
  }
  const rendered = await context.renderAsync();
  const photo = await rendered.saveAsync({ format: SaveFormat.JPEG, compress: 0.9 });
  return { uri: photo.uri, width: photo.width, height: photo.height };
}

