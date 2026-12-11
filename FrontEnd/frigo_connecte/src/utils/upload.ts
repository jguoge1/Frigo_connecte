// Multipart upload through XMLHttpRequest.
//
// Why not fetch + FormData: recent Expo SDKs replace the global fetch with a
// stricter implementation that rejects the React Native { uri, name, type }
// file part ("Unsupported FormDataPart implementation"). XMLHttpRequest keeps
// the native file streaming and works on every SDK version.

export interface UploadFile {
  uri: string;
  name: string;
  type: string;
}

export interface UploadResult {
  ok: boolean;
  status: number;
  text: string;
}

export class UploadTimeoutError extends Error {
  constructor() {
    super('Le serveur met trop de temps à répondre. Réessayez.');
    this.name = 'UploadTimeoutError';
  }
}

export function uploadFile(
  url: string,
  field: string,
  file: UploadFile,
  timeoutMs: number
): Promise<UploadResult> {
  return new Promise((resolve, reject) => {
    const formData = new FormData();
    // React Native's FormData accepts { uri, name, type } as a file part.
    formData.append(field, file as unknown as Blob);

    const xhr = new XMLHttpRequest();
    xhr.open('POST', url);
    xhr.timeout = timeoutMs;
    xhr.setRequestHeader('Accept', 'application/json');
    // No Content-Type header: React Native adds the multipart boundary itself.

    xhr.onload = () =>
      resolve({
        ok: xhr.status >= 200 && xhr.status < 300,
        status: xhr.status,
        text: xhr.responseText ?? '',
      });
    xhr.onerror = () =>
      reject(new Error('Impossible de joindre le serveur. Vérifiez le réseau et l’adresse de l’API.'));
    xhr.ontimeout = () => reject(new UploadTimeoutError());
    xhr.onabort = () => reject(new UploadTimeoutError());

    xhr.send(formData);
  });
}
