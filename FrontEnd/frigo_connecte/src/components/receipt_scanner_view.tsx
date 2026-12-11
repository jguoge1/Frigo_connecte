import React, { useEffect, useRef, useState } from 'react';
import {
  ActivityIndicator,
  Modal,
  StatusBar,
  StyleSheet,
  Text,
  TouchableOpacity,
  View,
} from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { CameraView, useCameraPermissions } from 'expo-camera';
import * as ImagePicker from 'expo-image-picker';
import { Feather } from '@expo/vector-icons';
import { Colors } from '../constants/theme';
import { ReceiptReviewView } from './receipt_review_view';
import { UploadTimeoutError, uploadFile } from '../utils/upload';

export interface ScannedItemPayload {
  name: string;
  quantity?: number;
  unit?: string | null;
  daysLeft?: number;
  icon?: string;
  raw?: string;
}

interface ScanReview {
  items: ScannedItemPayload[];
  store: string | null;
  hasWarnings: boolean;
}

const UPLOAD_TIMEOUT_MS = 90_000;

// FastAPI errors look like {"detail": "..."}: show the message, not the raw JSON.
const readErrorMessage = (status: number, text: string): string => {
  try {
    const detail = JSON.parse(text)?.detail;
    if (typeof detail === 'string' && detail) return detail;
  } catch {
    // not JSON: fall through
  }
  return `HTTP ${status}${text ? ` - ${text.slice(0, 200)}` : ''}`;
};

interface ReceiptScannerViewProps {
  apiBaseUrl: string;
  onBack: () => void;
  onItemsExtracted: (items: ScannedItemPayload[]) => Promise<void> | void;
}

const lightColors =
  (Colors as unknown as { light?: Record<string, string> }).light ??
  (Colors as unknown as Record<string, string>);
const primaryColor = lightColors.tint ?? lightColors.primary ?? '#1E7A53';
const textColor = lightColors.text ?? '#11261E';
const backgroundColor = '#F6F9F7';

export function ReceiptScannerView({
  apiBaseUrl,
  onBack,
  onItemsExtracted,
}: ReceiptScannerViewProps) {
  const cameraRef = useRef<CameraView | null>(null);
  const [permission, requestPermission] = useCameraPermissions();

  const [cameraModalVisible, setCameraModalVisible] = useState<boolean>(false);
  const [uploading, setUploading] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string>('');
  const [review, setReview] = useState<ScanReview | null>(null);

  useEffect(() => {
    if (cameraModalVisible && permission && !permission.granted && permission.canAskAgain) {
      requestPermission();
    }
  }, [cameraModalVisible, permission, requestPermission]);

  const uploadReceiptUri = async (
    uri: string,
    mimeType = 'image/jpeg',
    fileName = 'ticket.jpg'
  ) => {
    setUploading(true);
    setErrorMsg('');

    try {
      const cleanBase = apiBaseUrl.replace(/\/+$/, '');
      const response = await uploadFile(
        `${cleanBase}/fridge/scan-receipt`,
        'file',
        { uri, name: fileName, type: mimeType },
        UPLOAD_TIMEOUT_MS
      );

      if (!response.ok) {
        throw new Error(readErrorMessage(response.status, response.text));
      }

      let data: any;
      try {
        data = JSON.parse(response.text);
      } catch {
        throw new Error('Réponse inattendue du serveur.');
      }
      const rawItems: Array<{
        name: string;
        quantity?: number;
        unit?: string | null;
        days_left?: number;
        daysLeft?: number;
        icon?: string;
        raw?: string;
      }> = Array.isArray(data?.items) ? data.items : [];

      const mapped: ScannedItemPayload[] = rawItems
        .filter((it) => typeof it?.name === 'string' && it.name.trim().length > 0)
        .map((it) => ({
          name: it.name.trim(),
          quantity: it.quantity ?? 1,
          unit: it.unit ?? null,
          daysLeft: it.daysLeft ?? it.days_left ?? 7,
          icon: it.icon,
          raw: it.raw,
        }));

      setCameraModalVisible(false);

      if (mapped.length === 0) {
        setErrorMsg('Aucun produit trouvé sur ce ticket. Reprenez la photo de plus près, bien à plat.');
        return;
      }

      // The user picks what to add: nothing reaches the fridge before the review screen.
      setReview({
        items: mapped,
        store: typeof data?.store === 'string' ? data.store : null,
        hasWarnings: Array.isArray(data?.warnings) && data.warnings.length > 0,
      });
    } catch (err) {
      if (err instanceof UploadTimeoutError) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg(err instanceof Error ? err.message : 'Erreur lors de l’envoi');
      }
    } finally {
      setUploading(false);
    }
  };

  const handleOpenCamera = () => {
    setErrorMsg('');
    setCameraModalVisible(true);
  };

  const handleCapturePhoto = async () => {
    if (!cameraRef.current || uploading) return;
    try {
      const photo = await cameraRef.current.takePictureAsync({
        quality: 0.8,
        skipProcessing: false,
      });
      if (!photo?.uri) {
        setErrorMsg('Impossible de capturer la photo.');
        return;
      }
      await uploadReceiptUri(photo.uri, 'image/jpeg', 'ticket.jpg');
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Erreur caméra');
    }
  };

  const handlePickFromGallery = async () => {
    if (uploading) return;
    setErrorMsg('');

    const galleryPerm = await ImagePicker.requestMediaLibraryPermissionsAsync();
    if (!galleryPerm.granted) {
      setErrorMsg('Permission galerie refusée.');
      return;
    }

    const result = await ImagePicker.launchImageLibraryAsync({
      mediaTypes: ['images'],
      quality: 0.8,
      allowsEditing: false,
    });

    if (result.canceled || !result.assets?.[0]?.uri) return;

    const asset = result.assets[0];
    await uploadReceiptUri(
      asset.uri,
      asset.mimeType ?? 'image/jpeg',
      asset.fileName ?? 'ticket.jpg'
    );
  };

  if (review) {
    return (
      <ReceiptReviewView
        items={review.items}
        store={review.store}
        hasWarnings={review.hasWarnings}
        onBack={() => setReview(null)}
        onConfirm={onItemsExtracted}
      />
    );
  }

  return (
    <SafeAreaView style={styles.container}>
      <StatusBar barStyle="dark-content" />

      <View style={styles.content}>
        <TouchableOpacity style={styles.backButton} onPress={onBack} disabled={uploading}>
          <Feather name="chevron-left" size={18} color={textColor} />
          <Text style={styles.backButtonText}>Retour</Text>
        </TouchableOpacity>

        <Text style={styles.title}>Scannez votre ticket</Text>
        <Text style={styles.subtitle}>Vous choisirez les produits à ajouter à Mon frigo</Text>

        <View style={styles.frameCard}>
          <View style={styles.dashedBox}>
            <View style={styles.receiptMock}>
              <View style={styles.linePrimary} />
              <View style={styles.lineShort} />
              <View style={styles.lineMedium} />
              <View style={styles.lineShort} />
              <View style={styles.lineMedium} />
              <View style={styles.divider} />
              <View style={styles.lineFooter} />
            </View>
          </View>
          <Text style={styles.frameHint}>Alignez tout le ticket dans le cadre</Text>
        </View>

        <Text style={styles.tipText}>Astuce : surface plane et bonne lumière</Text>

        {uploading && (
          <View style={styles.feedbackRow}>
            <ActivityIndicator size="small" color={primaryColor} />
            <Text style={styles.feedbackText}>Lecture du ticket en cours...</Text>
          </View>
        )}

        {!!errorMsg && !uploading && (
          <Text style={styles.errorText}>{errorMsg}</Text>
        )}

        <View style={styles.actionsBottom}>
          <TouchableOpacity
            style={[styles.primaryBtn, uploading && styles.disabled]}
            onPress={handleOpenCamera}
            disabled={uploading}
          >
            <Text style={styles.primaryBtnText}>Prendre une photo</Text>
          </TouchableOpacity>

          <TouchableOpacity
            style={[styles.secondaryBtn, uploading && styles.disabled]}
            onPress={handlePickFromGallery}
            disabled={uploading}
          >
            <Text style={styles.secondaryBtnText}>Choisir dans la galerie</Text>
          </TouchableOpacity>
        </View>
      </View>

      <Modal
        visible={cameraModalVisible}
        animationType="slide"
        onRequestClose={() => {
          if (!uploading) {
            setCameraModalVisible(false);
          }
        }}
      >
        <SafeAreaView style={styles.cameraContainer}>
          <View style={styles.cameraTopBar}>
            <TouchableOpacity
              style={styles.cameraCloseBtn}
              onPress={() => setCameraModalVisible(false)}
              disabled={uploading}
            >
              <Feather name="x" size={20} color="#FFFFFF" />
              <Text style={styles.cameraCloseText}>Fermer</Text>
            </TouchableOpacity>
            <Text style={styles.cameraHeaderTitle}>Alignez le ticket</Text>
            <View style={styles.cameraSpacer} />
          </View>

          {!permission?.granted ? (
            <View style={styles.permBox}>
              <Text style={styles.permText}>
                Autorisez l&apos;accès à la caméra pour photographier le ticket.
              </Text>
              <TouchableOpacity style={styles.permBtn} onPress={requestPermission}>
                <Text style={styles.permBtnText}>Autoriser la caméra</Text>
              </TouchableOpacity>
            </View>
          ) : (
            <View style={styles.cameraPreviewWrap}>
              <CameraView ref={cameraRef} style={styles.cameraPreview} facing="back" />

              <View pointerEvents="none" style={styles.cameraOverlayGuide}>
                <View style={styles.cameraGuideBox} />
              </View>

              {uploading && (
                <View style={styles.cameraUploadingBadge}>
                  <ActivityIndicator size="small" color="#FFFFFF" />
                  <Text style={styles.cameraUploadingText}>Envoi en cours...</Text>
                </View>
              )}

              <View style={styles.cameraBottomBar}>
                <TouchableOpacity
                  style={[styles.shutterOuter, uploading && styles.disabled]}
                  onPress={handleCapturePhoto}
                  disabled={uploading}
                >
                  <View style={styles.shutterInner} />
                </TouchableOpacity>
              </View>
            </View>
          )}
        </SafeAreaView>
      </Modal>
    </SafeAreaView>
  );
}

const styles = StyleSheet.create({
  container: {
    flex: 1,
    backgroundColor,
  },
  content: {
    flex: 1,
    paddingHorizontal: 20,
    paddingTop: 12,
    paddingBottom: 16,
  },
  backButton: {
    flexDirection: 'row',
    alignItems: 'center',
    backgroundColor: '#FFFFFF',
    alignSelf: 'flex-start',
    paddingVertical: 8,
    paddingHorizontal: 14,
    borderRadius: 20,
    borderWidth: 1,
    borderColor: '#E2EAE5',
    marginBottom: 14,
  },
  backButtonText: {
    fontSize: 14,
    fontWeight: '600',
    color: textColor,
    marginLeft: 4,
  },
  title: {
    fontSize: 28,
    fontWeight: '800',
    color: textColor,
  },
  subtitle: {
    fontSize: 14,
    color: '#5C6B64',
    marginTop: 4,
    marginBottom: 18,
  },
  frameCard: {
    backgroundColor: '#16382C',
    borderRadius: 24,
    paddingVertical: 24,
    paddingHorizontal: 24,
    alignItems: 'center',
    justifyContent: 'center',
  },
  dashedBox: {
    width: '100%',
    borderWidth: 2,
    borderStyle: 'dashed',
    borderColor: 'rgba(255, 255, 255, 0.75)',
    borderRadius: 18,
    paddingVertical: 20,
    alignItems: 'center',
    justifyContent: 'center',
  },
  receiptMock: {
    width: 145,
    backgroundColor: '#FFFFFF',
    borderRadius: 6,
    padding: 14,
    gap: 8,
  },
  linePrimary: {
    height: 7,
    width: '65%',
    backgroundColor: '#98B2A6',
    borderRadius: 4,
  },
  lineShort: {
    height: 5,
    width: '50%',
    backgroundColor: '#D6E2DC',
    borderRadius: 3,
  },
  lineMedium: {
    height: 5,
    width: '75%',
    backgroundColor: '#D6E2DC',
    borderRadius: 3,
  },
  divider: {
    height: 1,
    backgroundColor: '#E2EAE5',
    marginVertical: 4,
  },
  lineFooter: {
    height: 6,
    width: '45%',
    backgroundColor: '#98B2A6',
    borderRadius: 3,
  },
  frameHint: {
    color: '#D8E6DF',
    fontSize: 14,
    fontWeight: '500',
    marginTop: 18,
  },
  tipText: {
    fontSize: 13,
    color: '#6B7972',
    marginTop: 12,
  },
  feedbackRow: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    marginTop: 12,
  },
  feedbackText: {
    fontSize: 13,
    fontWeight: '600',
    color: primaryColor,
  },
  errorText: {
    fontSize: 13,
    color: '#C62828',
    marginTop: 10,
  },
  actionsBottom: {
    marginTop: 'auto',
    gap: 10,
  },
  primaryBtn: {
    backgroundColor: primaryColor,
    borderRadius: 24,
    paddingVertical: 15,
    alignItems: 'center',
  },
  primaryBtnText: {
    color: '#FFFFFF',
    fontSize: 16,
    fontWeight: '700',
  },
  secondaryBtn: {
    backgroundColor: '#FFFFFF',
    borderRadius: 24,
    paddingVertical: 15,
    alignItems: 'center',
    borderWidth: 1.5,
    borderColor: '#C9D8D0',
  },
  secondaryBtnText: {
    color: textColor,
    fontSize: 16,
    fontWeight: '700',
  },
  disabled: {
    opacity: 0.5,
  },
  cameraContainer: {
    flex: 1,
    backgroundColor: '#0E1411',
  },
  cameraTopBar: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'space-between',
    paddingHorizontal: 16,
    paddingVertical: 12,
  },
  cameraCloseBtn: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    paddingVertical: 6,
    paddingHorizontal: 10,
  },
  cameraCloseText: {
    color: '#FFFFFF',
    fontSize: 15,
    fontWeight: '600',
  },
  cameraHeaderTitle: {
    color: '#FFFFFF',
    fontSize: 16,
    fontWeight: '700',
  },
  cameraSpacer: {
    width: 64,
  },
  cameraPreviewWrap: {
    flex: 1,
  },
  cameraPreview: {
    flex: 1,
  },
  cameraOverlayGuide: {
    ...StyleSheet.absoluteFill,
    justifyContent: 'center',
    alignItems: 'center',
    paddingHorizontal: 28,
  },
  cameraGuideBox: {
    width: '100%',
    height: '68%',
    borderWidth: 2,
    borderStyle: 'dashed',
    borderColor: 'rgba(255,255,255,0.8)',
    borderRadius: 20,
  },
  cameraUploadingBadge: {
    position: 'absolute',
    top: 16,
    alignSelf: 'center',
    flexDirection: 'row',
    alignItems: 'center',
    gap: 8,
    backgroundColor: 'rgba(17, 38, 30, 0.88)',
    paddingHorizontal: 16,
    paddingVertical: 8,
    borderRadius: 20,
  },
  cameraUploadingText: {
    color: '#FFFFFF',
    fontSize: 13,
    fontWeight: '600',
  },
  cameraBottomBar: {
    position: 'absolute',
    bottom: 32,
    left: 0,
    right: 0,
    alignItems: 'center',
  },
  shutterOuter: {
    width: 74,
    height: 74,
    borderRadius: 37,
    borderWidth: 4,
    borderColor: '#FFFFFF',
    justifyContent: 'center',
    alignItems: 'center',
    backgroundColor: 'rgba(255,255,255,0.2)',
  },
  shutterInner: {
    width: 56,
    height: 56,
    borderRadius: 28,
    backgroundColor: primaryColor,
  },
  permBox: {
    flex: 1,
    justifyContent: 'center',
    alignItems: 'center',
    paddingHorizontal: 24,
    gap: 16,
  },
  permText: {
    color: '#FFFFFF',
    fontSize: 15,
    textAlign: 'center',
  },
  permBtn: {
    backgroundColor: primaryColor,
    paddingVertical: 12,
    paddingHorizontal: 20,
    borderRadius: 20,
  },
  permBtnText: {
    color: '#FFFFFF',
    fontWeight: '700',
  },
});