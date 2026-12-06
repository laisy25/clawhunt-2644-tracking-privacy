// Synthetic fixture: forbidden device-identifier usage for scanner self-test.
export function legacyContext() {
  const info = wx.getSystemInfoSync();
  return { deviceId: info.deviceId, idfa: "00000000-0000-0000-0000-000000000000" };
}
