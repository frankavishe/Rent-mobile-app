import 'dart:convert';
import 'dart:io';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:path_provider/path_provider.dart';

import '../../core/api_client.dart';
import '../listings/models.dart';
import 'models.dart';
import 'scout_repository.dart';

/// On-device storage for Scout Mode: the assignment cache, the neighbourhood list and one
/// folder per visit draft (JSON + media). Behind an interface so tests run in memory (R7).
abstract class QueueStore {
  Future<List<Assignment>?> readAssignments();
  Future<void> writeAssignments(List<Assignment> items);

  Future<List<NeighborhoodRef>?> readNeighborhoods();
  Future<void> writeNeighborhoods(List<NeighborhoodRef> items);

  Future<List<VisitDraft>> listDrafts();
  Future<void> saveDraft(VisitDraft draft);

  /// Moves a captured file (camera cache) into the draft's own folder; returns its new path.
  Future<String> adoptFile(int assignmentId, String path);
  Future<void> deleteDraft(int assignmentId);

  /// Logout or role loss: nothing of Scout Mode may stay on the device (FR-017a).
  Future<void> clearAll();
}

class FileQueueStore implements QueueStore {
  FileQueueStore({Future<Directory> Function()? root}) : _rootFn = root ?? getApplicationDocumentsDirectory;

  final Future<Directory> Function() _rootFn;
  Directory? _root;

  Future<Directory> _dir([String? sub]) async {
    _root ??= Directory('${(await _rootFn()).path}/scout');
    final dir = Directory(sub == null ? _root!.path : '${_root!.path}/$sub');
    if (!dir.existsSync()) await dir.create(recursive: true);
    return dir;
  }

  Future<File> _file(String name) async => File('${(await _dir()).path}/$name');

  Future<Object?> _readJson(String name) async {
    final file = await _file(name);
    if (!file.existsSync()) return null;
    try {
      return jsonDecode(await file.readAsString());
    } on FormatException {
      return null;
    }
  }

  Future<void> _writeJson(File file, Object value) async {
    // Write then rename so a crash mid-write never leaves a half file.
    final tmp = File('${file.path}.tmp');
    await tmp.writeAsString(jsonEncode(value), flush: true);
    await tmp.rename(file.path);
  }

  @override
  Future<List<Assignment>?> readAssignments() async {
    final data = await _readJson('assignments.json');
    if (data is! List) return null;
    return [for (final a in data) Assignment.fromJson(a as Map<String, dynamic>)];
  }

  @override
  Future<void> writeAssignments(List<Assignment> items) async =>
      _writeJson(await _file('assignments.json'), [for (final a in items) a.toJson()]);

  @override
  Future<List<NeighborhoodRef>?> readNeighborhoods() async {
    final data = await _readJson('neighborhoods.json');
    if (data is! List) return null;
    return [for (final n in data) NeighborhoodRef.fromJson(n as Map<String, dynamic>)];
  }

  @override
  Future<void> writeNeighborhoods(List<NeighborhoodRef> items) async => _writeJson(
    await _file('neighborhoods.json'),
    [for (final n in items) {'slug': n.slug, 'name': n.name}],
  );

  @override
  Future<List<VisitDraft>> listDrafts() async {
    final drafts = await _dir('drafts');
    final result = <VisitDraft>[];
    for (final entry in drafts.listSync().whereType<Directory>()) {
      final file = File('${entry.path}/draft.json');
      if (!file.existsSync()) continue;
      try {
        result.add(VisitDraft.fromJson(jsonDecode(await file.readAsString()) as Map<String, dynamic>));
      } on FormatException {
        continue;
      }
    }
    return result;
  }

  @override
  Future<void> saveDraft(VisitDraft draft) async {
    final dir = await _dir('drafts/${draft.assignmentId}');
    await _writeJson(File('${dir.path}/draft.json'), draft.toJson());
  }

  @override
  Future<String> adoptFile(int assignmentId, String path) async {
    final dir = await _dir('drafts/$assignmentId');
    if (path.startsWith(dir.path)) return path;
    final name = path.split(RegExp(r'[/\\]')).last;
    final target = '${dir.path}/${DateTime.now().microsecondsSinceEpoch}_$name';
    try {
      return (await File(path).rename(target)).path;
    } on FileSystemException {
      // Different volume: copy, then remove the original.
      final copied = await File(path).copy(target);
      await File(path).delete();
      return copied.path;
    }
  }

  @override
  Future<void> deleteDraft(int assignmentId) async {
    final dir = await _dir('drafts/$assignmentId');
    await dir.delete(recursive: true);
  }

  @override
  Future<void> clearAll() async {
    final dir = await _dir();
    await dir.delete(recursive: true);
  }
}

/// For tests: same behaviour, nothing on disk. Survives a "restart" if the same instance is reused.
class MemoryQueueStore implements QueueStore {
  List<Assignment>? assignments;
  List<NeighborhoodRef>? neighborhoods;
  final Map<int, Map<String, dynamic>> drafts = {};
  int clears = 0;

  @override
  Future<List<Assignment>?> readAssignments() async => assignments;

  @override
  Future<void> writeAssignments(List<Assignment> items) async => assignments = List.of(items);

  @override
  Future<List<NeighborhoodRef>?> readNeighborhoods() async => neighborhoods;

  @override
  Future<void> writeNeighborhoods(List<NeighborhoodRef> items) async => neighborhoods = List.of(items);

  @override
  Future<List<VisitDraft>> listDrafts() async => [for (final d in drafts.values) VisitDraft.fromJson(d)];

  @override
  Future<void> saveDraft(VisitDraft draft) async => drafts[draft.assignmentId] = draft.toJson();

  @override
  Future<String> adoptFile(int assignmentId, String path) async => path;

  @override
  Future<void> deleteDraft(int assignmentId) async => drafts.remove(assignmentId);

  @override
  Future<void> clearAll() async {
    clears++;
    assignments = null;
    neighborhoods = null;
    drafts.clear();
  }
}

final queueStoreProvider = Provider<QueueStore>((ref) => FileQueueStore());

enum ScoutNoticeKind {
  /// Visit uploaded.
  uploaded,

  /// Upload refused for good (404/409: reassigned or closed); the draft was removed.
  discarded,

  /// The assignment disappeared from a refresh; its cached data and draft were removed.
  removed,
}

class ScoutNotice {
  const ScoutNotice(this.kind, this.assignmentId);

  final ScoutNoticeKind kind;
  final int assignmentId;
}

/// Latest Scout Mode notice, for SnackBars. A new object on every event.
class ScoutNoticeNotifier extends Notifier<ScoutNotice?> {
  @override
  ScoutNotice? build() => null;

  void emit(ScoutNotice notice) => state = notice;
}

final scoutNoticeProvider = NotifierProvider<ScoutNoticeNotifier, ScoutNotice?>(ScoutNoticeNotifier.new);

/// Visit drafts by assignment id. Saves every change to the [QueueStore] and uploads queued
/// drafts on [submitPending] (Scout tab open, app resume, tap).
class VisitQueueNotifier extends AsyncNotifier<Map<int, VisitDraft>> {
  bool _running = false;

  QueueStore get _store => ref.read(queueStoreProvider);

  @override
  Future<Map<int, VisitDraft>> build() async {
    final drafts = await _store.listDrafts();
    return {
      for (final d in drafts)
        // An upload cut short by the app closing is simply queued again.
        d.assignmentId: d.state == DraftState.uploading ? (d..state = DraftState.waiting) : d,
    };
  }

  Map<int, VisitDraft> get _current => state.value ?? const {};

  void _put(VisitDraft draft) => state = AsyncData({..._current, draft.assignmentId: draft});

  void _drop(int assignmentId) => state = AsyncData({..._current}..remove(assignmentId));

  Future<void> save(VisitDraft draft) async {
    await future;
    await _store.saveDraft(draft);
    _put(draft);
  }

  Future<String> adoptFile(int assignmentId, String path) => _store.adoptFile(assignmentId, path);

  Future<void> discard(int assignmentId) async {
    await future;
    await _store.deleteDraft(assignmentId);
    _drop(assignmentId);
  }

  /// Removes drafts whose assignment is no longer ours. Returns the removed assignment ids.
  Future<List<int>> retainOnly(Set<int> assignmentIds) async {
    final drafts = await future;
    final gone = [for (final id in drafts.keys) if (!assignmentIds.contains(id)) id];
    for (final id in gone) {
      await _store.deleteDraft(id);
      _drop(id);
    }
    return gone;
  }

  /// Uploads every waiting or failed draft, one at a time. Safe to call often.
  Future<void> submitPending() async {
    if (_running) return;
    _running = true;
    try {
      final drafts = await future;
      final pending = drafts.values
          .where((d) => d.state == DraftState.waiting || d.state == DraftState.failed)
          .toList();
      for (final draft in pending) {
        _put(draft.copy()..state = DraftState.uploading);
        try {
          await ref.read(scoutRepositoryProvider).submitVisit(draft);
          await _store.deleteDraft(draft.assignmentId);
          _drop(draft.assignmentId);
          ref.read(scoutNoticeProvider.notifier).emit(ScoutNotice(ScoutNoticeKind.uploaded, draft.assignmentId));
        } on ApiException catch (e) {
          if (e.statusCode == 404 || e.statusCode == 409) {
            await _store.deleteDraft(draft.assignmentId);
            _drop(draft.assignmentId);
            ref
                .read(scoutNoticeProvider.notifier)
                .emit(ScoutNotice(ScoutNoticeKind.discarded, draft.assignmentId));
          } else {
            // Same draft, same client_visit_id: the retry can never create a second visit.
            final failed = draft.copy()
              ..state = DraftState.failed
              ..lastError = e.code;
            await _store.saveDraft(failed);
            _put(failed);
          }
        }
      }
    } finally {
      _running = false;
    }
  }

  Future<void> clearAll() async {
    await future;
    await _store.clearAll();
    state = const AsyncData({});
  }
}

final visitQueueProvider = AsyncNotifierProvider<VisitQueueNotifier, Map<int, VisitDraft>>(
  VisitQueueNotifier.new,
);
