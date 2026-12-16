; Story Shorts runs its pipeline steps (renders, the story writer) as copies of itself. Before installing,
; end them all, so the update never stops with "Story Shorts cannot be closed".
!macro customCheckAppRunning
  nsExec::Exec 'taskkill /IM "Story Shorts.exe" /T /F'
  Sleep 1500
!macroend

; Updating normally runs the OLD version's uninstaller first. On some PCs that old uninstaller fails
; (it reports "cannot be closed" even with nothing running) and the update stops. Skip it: forget the
; old uninstall entry and install the new files over the old ones in the same folder. The user's videos
; (Documents\Story Shorts) and settings (AppData) are never touched.
!macro customInit
  nsExec::Exec 'taskkill /IM "Story Shorts.exe" /T /F'
  DeleteRegValue HKCU "${UNINSTALL_REGISTRY_KEY}" "UninstallString"
  DeleteRegValue HKCU "${UNINSTALL_REGISTRY_KEY}" "QuietUninstallString"
  !ifdef UNINSTALL_REGISTRY_KEY_2
    DeleteRegValue HKCU "${UNINSTALL_REGISTRY_KEY_2}" "UninstallString"
    DeleteRegValue HKCU "${UNINSTALL_REGISTRY_KEY_2}" "QuietUninstallString"
  !endif
!macroend
