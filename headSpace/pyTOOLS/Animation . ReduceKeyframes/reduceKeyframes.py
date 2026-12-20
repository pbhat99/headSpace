# Keyframe Reducer v1.4 (originally v1.2 by Richard Frazer)
# http://www.richardfrazer.com/tools-tutorials/keyframe-reduction-script-for-nuke/

import heapq
import math
import nuke
import nukescripts


ALGORITHMS = (
    'Extrema + Refinement',
    'Divide & Conquer (RDP)',
)

JITTER_MODES = (
    'Auto',
    'Off',
    'Light',
    'Medium',
    'Strong',
)

FRAME_RANGE_MODES = (
    'global',
    'input',
    'in-out',
    'custom',
)

# Normalized cubic/quadratic Savitzky-Golay smoothing kernels
_SG_KERNELS = {
    5: (-3.0, 12.0, 17.0, 12.0, -3.0),                          # sum = 35
    7: (-2.0, 3.0, 6.0, 7.0, 6.0, 3.0, -2.0),                   # sum = 21
    9: (-21.0, 14.0, 39.0, 54.0, 59.0, 54.0, 39.0, 14.0, -21.0),  # sum = 231
    11: (-36.0, 9.0, 44.0, 69.0, 84.0, 89.0, 84.0, 69.0, 44.0, 9.0, -36.0),  # sum = 429
}


class doReduceKeyframesPanel(nukescripts.PythonPanel):
    def __init__(self, targets, range_presets, default_mode='input'):
        nukescripts.PythonPanel.__init__(self, 'Reduce keyframes in selected animation?')
        self.setMinimumSize(720, 190)

        self._targets = list(targets)
        self._range_presets = dict(range_presets)
        self._updating_range = False

        initial_range = self._format_range(default_mode)
        self.tFrameRangeMode = nuke.Enumeration_Knob(
            'tFrameRangeMode',
            'Frame range',
            list(FRAME_RANGE_MODES),
        )
        self.tFrameRangeMode.setValue(default_mode)
        self.tFrameRangeMode.setTooltip('Select frame range preset (global, input, in-out, or custom).')

        self.tFrameRange = nuke.String_Knob(
            'tFrameRange',
            '',
            initial_range,
        )
        self.tFrameRange.clearFlag(nuke.STARTLINE)
        self.tFrameRange.setTooltip('Frame range to simplify (e.g. 1-100).')

        self.tAlgorithm = nuke.Enumeration_Knob('tAlgorithm', 'Algorithm', list(ALGORITHMS))
        self.tAlgorithm.setValue(ALGORITHMS[0])
        self.tAlgorithm.setTooltip(
            'Extrema + Refinement: preserves peaks/valleys/corners and suppresses jitter.\n'
            'Divide & Conquer (RDP): splits segments by largest vertical error.'
        )

        self.tReductionPercent = nuke.Double_Knob('tReductionPercent', 'Reduction (%)')
        self.tReductionPercent.setValue(75.0)
        self.tReductionPercent.setRange(0.0, 100.0)
        self.tReductionPercent.setEnabled(False)
        self.tReductionPercent.setTooltip(
            'Percentage of keyframes to remove inside the frame range '
            '(0% = keep all, 100% = endpoints only).\n'
            'Disabled while Auto is enabled; unchecking Auto autofills an estimate.'
        )

        self.pcText = nuke.Text_Knob('pcText', '', '%')
        self.pcText.clearFlag(nuke.STARTLINE)

        self.tAutoReduction = nuke.Boolean_Knob('tAutoReduction', 'Auto', True)
        self.tAutoReduction.clearFlag(nuke.STARTLINE)
        self.tAutoReduction.setTooltip(
            'Run per-curve automatic reduction (rounded to integer).\n'
            'Uncheck to autofill an estimate and adjust manually.'
        )

        self.tJitterMode = nuke.Enumeration_Knob('tJitterMode', 'Jitter Smoothing', list(JITTER_MODES))
        self.tJitterMode.setValue('Auto')
        self.tJitterMode.setTooltip(
            'Smooth high-frequency frame-to-frame jitter before placing keyframes.\n'
            'Auto detects jitter automatically while leaving clean curves/corners untouched.'
        )

        for knob in (
            self.tFrameRangeMode,
            self.tFrameRange,
            self.tAlgorithm,
            self.tReductionPercent,
            self.pcText,
            self.tAutoReduction,
            self.tJitterMode,
        ):
            self.addKnob(knob)

    def _format_range(self, mode):
        bounds = self._range_presets.get(mode)
        if bounds is None:
            bounds = self._range_presets.get('global', (1, 100))
        return '%s-%s' % (bounds[0], bounds[1])

    def _parse_current_range(self):
        try:
            fr = nuke.FrameRange(self.tFrameRange.value())
            first, last = int(fr.first()), int(fr.last())
            if first < last:
                return first, last
        except Exception:
            pass
        return self._range_presets.get('input', self._range_presets.get('global', (1, 100)))

    def knobChanged(self, knob):
        if self._updating_range:
            return
        if knob is self.tFrameRangeMode:
            mode = self.tFrameRangeMode.value()
            if mode in self._range_presets:
                self._updating_range = True
                try:
                    self.tFrameRange.setValue(self._format_range(mode))
                finally:
                    self._updating_range = False
        elif knob is self.tFrameRange:
            mode = self.tFrameRangeMode.value()
            if mode != 'custom' and self.tFrameRange.value().strip() != self._format_range(mode):
                self._updating_range = True
                try:
                    self.tFrameRangeMode.setValue('custom')
                finally:
                    self._updating_range = False
        elif knob is self.tAutoReduction:
            auto_on = bool(self.tAutoReduction.value())
            self.tReductionPercent.setEnabled(not auto_on)
            if not auto_on:
                first_frame, last_frame = self._parse_current_range()
                est = estimate_auto_reduction_percent(
                    self._targets,
                    first_frame,
                    last_frame,
                    jitter_mode=self.tJitterMode.value(),
                )
                self.tReductionPercent.setValue(float(int(round(est))))


def resolve_curve_targets(node, anim_names):
    """Resolve Nuke animation curve paths into unique (knob, channel_index, anim_name) tuples."""
    targets = []
    seen = set()

    for anim_name in anim_names:
        parts = anim_name.split('.', 1)
        knob_name = parts[0]
        knob = node.knob(knob_name)

        if knob is None or not hasattr(knob, 'copyAnimation') or not hasattr(knob, 'arraySize'):
            print('Skipping unsupported animation target: %s' % anim_name)
            continue

        idx = _find_channel_index(knob, knob_name, anim_name, parts[1] if len(parts) > 1 else None)
        if idx is None or idx < 0 or idx >= knob.arraySize():
            print('Could not resolve channel index for: %s' % anim_name)
            continue

        key = (knob.name(), idx)
        if key not in seen:
            seen.add(key)
            targets.append((knob, idx, anim_name))

    return targets


def _find_channel_index(knob, knob_name, anim_name, suffix):
    """Map an animation curve name/suffix to its numeric channel index on an Array_Knob."""
    if suffix is None:
        return 0

    for idx in range(knob.arraySize()):
        if knob.names(idx) == suffix:
            return idx

    if suffix.isdigit():
        idx = int(suffix)
        if 0 <= idx < knob.arraySize():
            return idx

    tcl_cmd = 'lsearch [in {%s} {animations}] {%s}' % (knob_name, anim_name)
    try:
        idx = int(nuke.tcl(tcl_cmd))
        if idx >= 0:
            return idx
    except Exception:
        pass

    return None


def get_keyframe_bounds(targets):
    """Return (first_frame, last_frame) across all resolved curve targets, or root bounds."""
    first_frames = []
    last_frames = []

    for knob, idx, _ in targets:
        if knob.isAnimated(idx):
            curve = knob.animation(idx)
            if curve is not None:
                keys = curve.keys()
                if keys:
                    first_frames.append(keys[0].x)
                    last_frames.append(keys[-1].x)

    if first_frames and last_frames:
        return int(math.floor(min(first_frames))), int(math.ceil(max(last_frames)))

    return int(nuke.root().firstFrame()), int(nuke.root().lastFrame())


def get_frame_range_presets(targets):
    """Return dict of {'global': (f, l), 'input': (f, l), 'in-out': (f, l)}."""
    global_range = (int(nuke.root().firstFrame()), int(nuke.root().lastFrame()))
    input_range = get_keyframe_bounds(targets)

    in_out_range = global_range
    try:
        viewer = nuke.activeViewer()
        if viewer is not None:
            viewer_node = viewer.node()
            if viewer_node is not None and 'frame_range' in viewer_node.knobs():
                fr = nuke.FrameRange(viewer_node['frame_range'].value())
                first, last = int(fr.first()), int(fr.last())
                if first <= last:
                    in_out_range = (first, last)
    except Exception:
        pass

    return {
        'global': global_range,
        'input': input_range,
        'in-out': in_out_range,
    }


def estimate_auto_reduction_percent(targets, first_frame, last_frame, jitter_mode='Auto'):
    """Estimate a safe starting reduction (%) across selected curve targets."""
    if first_frame >= last_frame:
        return 75.0

    estimates = []
    for knob, idx, _ in targets:
        try:
            if not knob.isAnimated(idx):
                continue
            curve = knob.animation(idx)
            if curve is None:
                continue
            orig_keys = curve.keys()
            keys_in_range = [k for k in orig_keys if first_frame <= k.x <= last_frame]
            in_range_count = len(keys_in_range)
            if in_range_count <= 2:
                continue

            orig_vals = {
                frame: curve.evaluate(frame)
                for frame in range(first_frame, last_frame + 1)
            }
            target_vals, sigma_est = _prepare_target_values(
                orig_vals, first_frame, last_frame, jitter_mode
            )
            curve_height = max(target_vals.values()) - min(target_vals.values())
            if curve_height == 0.0:
                estimates.append(100.0 * (1.0 - (2.0 / float(in_range_count))))
                continue

            if jitter_mode == 'Off':
                tol = 0.015 * curve_height
            else:
                tol = max(0.015 * curve_height, 1.5 * sigma_est)

            temp_knob = nuke.Double_Knob('_auto_reduce_est')
            temp_knob.setAnimated()
            temp_knob.setValueAt(target_vals[first_frame], first_frame)
            temp_knob.setValueAt(target_vals[last_frame], last_frame)
            temp_curve = temp_knob.animation(0)
            keyed_frames = {first_frame, last_frame}

            extrema_frames, corner_frames = _compute_extrema_and_corners(
                target_vals, orig_vals, first_frame, last_frame, sigma_est
            )
            max_keys = min(in_range_count, 200)

            for candidate_list in (corner_frames, extrema_frames):
                for frame in candidate_list:
                    if len(keyed_frames) >= max_keys:
                        break
                    _, max_error = _find_worst_frame(
                        target_vals, temp_curve, first_frame, last_frame, keyed_frames
                    )
                    if max_error <= tol:
                        break
                    if frame not in keyed_frames:
                        temp_knob.setValueAt(target_vals[frame], frame)
                        keyed_frames.add(frame)

            while len(keyed_frames) < max_keys:
                worst_frame, max_error = _find_worst_frame(
                    target_vals, temp_curve, first_frame, last_frame, keyed_frames
                )
                if worst_frame is None or max_error <= tol:
                    break
                temp_knob.setValueAt(target_vals[worst_frame], worst_frame)
                keyed_frames.add(worst_frame)

            pct = 100.0 * (1.0 - (float(len(keyed_frames)) / float(in_range_count)))
            estimates.append(min(max(pct, 0.0), 100.0))
        except Exception:
            continue

    if not estimates:
        return 75.0

    # Conservative: use the lowest reduction across selected curves to preserve detail
    return float(int(round(min(estimates))))


def _median(values):
    """Return the median of a non-empty sequence of numbers."""
    ordered = sorted(values)
    n = len(ordered)
    mid = n // 2
    if n % 2 == 1:
        return ordered[mid]
    return 0.5 * (ordered[mid - 1] + ordered[mid])


def _savitzky_golay_pass(series, window):
    """Apply one 1D Savitzky-Golay pass using point-reflection padding at boundaries."""
    n = len(series)
    if n < window:
        return list(series)

    kernel = _SG_KERNELS[window]
    denom = sum(kernel)
    half = window // 2
    out = [0.0] * n

    for i in range(n):
        acc = 0.0
        for offset in range(-half, half + 1):
            idx = i + offset
            if idx < 0:
                # Point-symmetric reflection preserves boundary value & linear slope
                ref = min(-idx, n - 1)
                val = 2.0 * series[0] - series[ref]
            elif idx >= n:
                ref = max(2 * (n - 1) - idx, 0)
                val = 2.0 * series[-1] - series[ref]
            else:
                val = series[idx]
            acc += kernel[offset + half] * val
        out[i] = acc / denom

    return out


def _estimate_jitter_sigma(series):
    """Estimate frame-to-frame noise std from 5-pt Savitzky-Golay residuals (0 on clean splines/corners)."""
    if len(series) < 5:
        return 0.0
    smoothed = _savitzky_golay_pass(series, 5)
    residuals = [abs(series[i] - smoothed[i]) for i in range(2, len(series) - 2)]
    if not residuals:
        return 0.0
    # For white Gaussian noise, median(|y - sg5(y)|) ~= 0.483 * sigma
    return _median(residuals) / 0.483


def _prepare_target_values(orig_vals, first_frame, last_frame, jitter_mode):
    """Return (guide_vals_dict, sigma_est) with optional Savitzky-Golay jitter smoothing."""
    frames = list(range(first_frame, last_frame + 1))
    series = [orig_vals[f] for f in frames]
    curve_height = max(series) - min(series)
    sigma_est = _estimate_jitter_sigma(series)

    if jitter_mode == 'Off' or curve_height == 0.0 or len(series) < 5:
        return dict(orig_vals), sigma_est

    smoothed = list(series)
    if jitter_mode == 'Auto':
        rel_noise = sigma_est / curve_height
        if rel_noise <= 0.001:
            return dict(orig_vals), sigma_est
        if rel_noise < 0.01:
            smoothed = _savitzky_golay_pass(smoothed, 7)
        elif rel_noise < 0.04:
            smoothed = _savitzky_golay_pass(smoothed, 9)
            smoothed = _savitzky_golay_pass(smoothed, 7)
        else:
            smoothed = _savitzky_golay_pass(smoothed, 11)
            smoothed = _savitzky_golay_pass(smoothed, 9)
    elif jitter_mode == 'Light':
        smoothed = _savitzky_golay_pass(smoothed, 5)
    elif jitter_mode == 'Medium':
        smoothed = _savitzky_golay_pass(smoothed, 7)
        smoothed = _savitzky_golay_pass(smoothed, 7)
    elif jitter_mode == 'Strong':
        smoothed = _savitzky_golay_pass(smoothed, 11)
        smoothed = _savitzky_golay_pass(smoothed, 9)

    guide_vals = {frame: smoothed[idx] for idx, frame in enumerate(frames)}
    return guide_vals, sigma_est


def _compute_extrema_and_corners(guide_vals, orig_vals, first_frame, last_frame, sigma_est):
    """Return sorted lists of prominent interior extrema and sharp corner frames."""
    frames = list(range(first_frame, last_frame + 1))
    n = len(frames)
    if n < 3:
        return [], []

    series = [guide_vals[f] for f in frames]
    curve_height = max(series) - min(series)
    noise_floor = max(2.5 * sigma_est, 1e-9 * max(1.0, curve_height))

    # 1. Detect local maxima/minima (handling flat plateaus by taking plateau midpoint)
    extrema_indices = []
    i = 1
    while i < n - 1:
        left_diff = series[i] - series[i - 1]
        j = i
        while j < n - 1 and series[j + 1] == series[i]:
            j += 1
        if j < n - 1:
            right_diff = series[j + 1] - series[j]
            if (left_diff > 0.0 and right_diff < 0.0) or (left_diff < 0.0 and right_diff > 0.0):
                extrema_indices.append(((i + j) // 2, left_diff > 0.0))
        i = j + 1

    # 2. Score each extremum by 1D topographic prominence
    scored_extrema = []
    for idx, is_peak in extrema_indices:
        val = series[idx]
        if is_peak:
            left_min = val
            for k in range(idx - 1, -1, -1):
                if series[k] < left_min:
                    left_min = series[k]
                if series[k] > val:
                    break
            right_min = val
            for k in range(idx + 1, n):
                if series[k] < right_min:
                    right_min = series[k]
                if series[k] > val:
                    break
            prominence = min(val - left_min, val - right_min)
        else:
            left_max = val
            for k in range(idx - 1, -1, -1):
                if series[k] > left_max:
                    left_max = series[k]
                if series[k] < val:
                    break
            right_max = val
            for k in range(idx + 1, n):
                if series[k] > right_max:
                    right_max = series[k]
                if series[k] < val:
                    break
            prominence = min(left_max - val, right_max - val)

        if prominence > noise_floor:
            scored_extrema.append((prominence, frames[idx]))

    scored_extrema.sort(key=lambda item: item[0], reverse=True)

    # 3. Detect sharp corners (velocity discontinuities) on clean/low-noise curves
    scored_corners = []
    if sigma_est <= 0.002 * curve_height and curve_height > 0.0:
        d2 = [
            abs(orig_vals[frames[k + 1]] - 2.0 * orig_vals[frames[k]] + orig_vals[frames[k - 1]])
            for k in range(1, n - 1)
        ]
        med_d2 = _median(d2)
        corner_thresh = max(6.0 * med_d2, 0.03 * curve_height)
        for k, val in enumerate(d2, start=1):
            if val > corner_thresh:
                scored_corners.append((val, frames[k]))
        scored_corners.sort(key=lambda item: item[0], reverse=True)

    return [f for _, f in scored_extrema], [f for _, f in scored_corners]


def _find_worst_frame(target_vals, temp_curve, start_frame, end_frame, keyed_frames):
    """Return (worst_frame, max_error) for integer frames strictly inside (start_frame, end_frame)."""
    worst_frame = None
    max_error = 0.0

    for frame in range(start_frame + 1, end_frame):
        if frame in keyed_frames:
            continue
        error = abs(target_vals[frame] - temp_curve.evaluate(frame))
        if error > max_error:
            max_error = error
            worst_frame = frame

    return worst_frame, max_error


def _reduce_extrema_refinement(
    temp_knob, temp_curve, target_vals, orig_vals, first_frame, last_frame, target_keys, sigma_est
):
    """Seed prominent extrema/corners first, then refine worst vertical errors up to target_keys."""
    keyed_frames = {first_frame, last_frame}

    extrema_frames, corner_frames = _compute_extrema_and_corners(
        target_vals, orig_vals, first_frame, last_frame, sigma_est
    )

    # Seed corners and major extrema up to target_keys
    for candidate_list in (corner_frames, extrema_frames):
        for frame in candidate_list:
            if len(keyed_frames) >= target_keys:
                break
            if frame not in keyed_frames:
                temp_knob.setValueAt(target_vals[frame], frame)
                keyed_frames.add(frame)

    # Fill any remaining key budget by inserting at the largest curve error
    while len(keyed_frames) < target_keys:
        worst_frame, max_error = _find_worst_frame(
            target_vals, temp_curve, first_frame, last_frame, keyed_frames
        )
        if worst_frame is None or max_error <= 1e-9:
            break
        temp_knob.setValueAt(target_vals[worst_frame], worst_frame)
        keyed_frames.add(worst_frame)


def _reduce_rdp_budget(temp_knob, temp_curve, target_vals, first_frame, last_frame, target_keys):
    """Best-first Ramer-Douglas-Peucker split using a max-heap up to target_keys."""
    keyed_frames = {first_frame, last_frame}
    heap = []

    def push_segment(seg_start, seg_end):
        if seg_end - seg_start <= 1:
            return
        worst_frame, max_error = _find_worst_frame(
            target_vals, temp_curve, seg_start, seg_end, keyed_frames
        )
        if worst_frame is not None and max_error > 1e-9:
            heapq.heappush(heap, (-max_error, seg_start, seg_end, worst_frame))

    push_segment(first_frame, last_frame)

    while heap and len(keyed_frames) < target_keys:
        _, seg_start, seg_end, worst_frame = heapq.heappop(heap)
        if worst_frame in keyed_frames:
            continue
        temp_knob.setValueAt(target_vals[worst_frame], worst_frame)
        keyed_frames.add(worst_frame)
        push_segment(seg_start, worst_frame)
        push_segment(worst_frame, seg_end)


def _reduce_curve(
    original_curve,
    first_frame,
    last_frame,
    reduction_percent,
    algorithm,
    jitter_mode,
    temp_name,
):
    """Simplify original_curve over [first_frame, last_frame] by reduction_percent."""
    orig_keys = original_curve.keys()
    orig_first_frame = orig_keys[0].x
    orig_last_frame = orig_keys[-1].x

    keys_in_range = [k for k in orig_keys if first_frame <= k.x <= last_frame]
    in_range_count = len(keys_in_range)
    if in_range_count <= 2:
        return None

    keep_ratio = max(0.0, min(1.0, (100.0 - reduction_percent) / 100.0))
    target_keys = max(2, int(round(in_range_count * keep_ratio)))
    target_keys = min(target_keys, in_range_count)

    orig_vals = {
        frame: original_curve.evaluate(frame)
        for frame in range(first_frame, last_frame + 1)
    }

    target_vals, sigma_est = _prepare_target_values(
        orig_vals, first_frame, last_frame, jitter_mode
    )

    # Anchor endpoints to original values if keys exist outside the reduced range
    start_val = orig_vals[first_frame] if first_frame > orig_first_frame else target_vals[first_frame]
    end_val = orig_vals[last_frame] if last_frame < orig_last_frame else target_vals[last_frame]

    temp_knob = nuke.Double_Knob(temp_name)
    temp_knob.setAnimated()
    temp_knob.setValueAt(start_val, first_frame)
    temp_knob.setValueAt(end_val, last_frame)
    temp_curve = temp_knob.animation(0)

    # Preserve original keys outside the selected frame range
    if first_frame > orig_first_frame or last_frame < orig_last_frame:
        outside_keys = [k for k in orig_keys if k.x < first_frame or k.x > last_frame]
        if outside_keys:
            temp_curve.addKey(outside_keys)

    curve_height = max(target_vals.values()) - min(target_vals.values())
    if curve_height == 0.0 or target_keys <= 2:
        return temp_curve

    if algorithm == ALGORITHMS[0]:
        _reduce_extrema_refinement(
            temp_knob, temp_curve, target_vals, orig_vals, first_frame, last_frame, target_keys, sigma_est
        )
    else:
        _reduce_rdp_budget(
            temp_knob, temp_curve, target_vals, first_frame, last_frame, target_keys
        )

    return temp_curve


def doReduceKeyframes():
    node = nuke.thisNode()
    anim_names = nuke.animations()

    if node is None or not anim_names:
        nuke.message('No animation curves selected.')
        return

    targets = resolve_curve_targets(node, anim_names)
    if not targets:
        nuke.message('No supported animation curves found to reduce.')
        return

    range_presets = get_frame_range_presets(targets)
    panel = doReduceKeyframesPanel(
        targets,
        range_presets,
        default_mode='input',
    )

    if not panel.showModalDialog():
        return

    auto_reduction = bool(panel.tAutoReduction.value())
    reduction_percent = min(max(panel.tReductionPercent.value(), 0.0), 100.0)
    if not auto_reduction and reduction_percent <= 0.0:
        print('Reduction (%) is 0; no changes applied.')
        return

    algorithm = panel.tAlgorithm.value()
    jitter_mode = panel.tJitterMode.value()

    try:
        frame_range = nuke.FrameRange(panel.tFrameRange.value())
        first_frame = int(frame_range.first())
        last_frame = int(frame_range.last())
    except Exception as exc:
        nuke.message('Invalid frame range "%s": %s' % (panel.tFrameRange.value(), exc))
        return

    if first_frame >= last_frame:
        nuke.message(
            'Frame range start (%s) must be less than end (%s).' % (first_frame, last_frame)
        )
        return

    undo = nuke.Undo()
    undo.begin('Reduce keyframes')
    try:
        for knob, idx, anim_name in targets:
            if not knob.isAnimated(idx):
                print('No animation found in %s' % anim_name)
                continue

            original_curve = knob.animation(idx)
            if original_curve is None:
                print('No animation curve found in %s' % anim_name)
                continue

            orig_keys = original_curve.keys()
            orig_key_count = len(orig_keys)

            if orig_key_count == 0:
                print('Skipping %s (expression-driven or no keyframes).' % anim_name)
                continue

            if orig_key_count <= 2:
                print('Skipping %s (already %d keyframes).' % (anim_name, orig_key_count))
                continue

            if auto_reduction:
                curve_reduction = float(int(round(estimate_auto_reduction_percent(
                    [(knob, idx, anim_name)],
                    first_frame,
                    last_frame,
                    jitter_mode=jitter_mode,
                ))))
            else:
                curve_reduction = reduction_percent

            if curve_reduction <= 0.0:
                print('Skipping %s (target reduction is 0%%).' % anim_name)
                continue

            reduced_curve = _reduce_curve(
                original_curve,
                first_frame,
                last_frame,
                curve_reduction,
                algorithm,
                jitter_mode,
                'temp_%s_%d' % (knob.name(), idx),
            )
            if reduced_curve is None:
                print('Skipping %s (2 or fewer keyframes in frame range).' % anim_name)
                continue

            knob.copyAnimation(idx, reduced_curve)

            final_key_count = len(knob.animation(idx).keys())
            achieved_reduction = 100.0 * (1.0 - (float(final_key_count) / float(orig_key_count)))
            mode_tag = 'Auto=%d%%' % int(curve_reduction) if auto_reduction else 'Target=%.1f%%' % curve_reduction
            print(
                '%s[%d] (%s, %s, Jitter=%s): %d -> %d keys (%.1f%% reduced)'
                % (
                    knob.name(),
                    idx,
                    algorithm,
                    mode_tag,
                    jitter_mode,
                    orig_key_count,
                    final_key_count,
                    achieved_reduction,
                )
            )
    finally:
        undo.end()
