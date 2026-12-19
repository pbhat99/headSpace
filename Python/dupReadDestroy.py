'''
Duplicate Read Destroyer
By Nathan Rusch
Updated August 22, 2011

This module implements classes for removing duplicate Read nodes from a Nuke
script. The DupReadDestroyer class also includes a static method that can be
passed a list of nodes and a list of knobs to consider when de-duplicating,
thus bypassing any class instantiation.

The module also includes a PythonPanel-derived GUI for specifying criteria.
'''
from __future__ import with_statement

import collections
import logging
import re

import nuke #@UnresolvedImport
import nukescripts #@UnresolvedImport

logging.basicConfig(format='%(name)s : %(levelname)s : %(message)s', level=logging.INFO)
_logger = logging.getLogger(__name__)

GUI_ENABLED = nuke.GUI

class DupReadDestroyer(object):
	'''
	Class for managing removal of duplicate Read nodes. It will
	accept an arbitrary dict of knob name : bool pairs to use,
	as well as a '__regex' kwarg if name filtering is desired.
	If present, these kwargs will bypass the PythonPanels-based
	GUI prompt for user input. Unrecognized kwargs will be ignored.
	'''
	BASE_KWARGS = ('__regex', 'file', 'proxy', 'format', 'first', 'last',
					 'frame', 'origfirst', 'origlast', 'on_error', 'colorspace',
					 'premultiplied', 'raw', 'sequence', 'edit_num', 'label')

	def __init__(self, useSelection=False, context=nuke.root(), **kwargs):
		self.useSelection = useSelection
		self.setContext(context)
		self.criteria = {}
		if not (kwargs or GUI_ENABLED):
			raise ValueError('Filter criteria kwargs required in non-GUI mode.')
		for k, v in kwargs.iteritems():
			if k in self.BASE_KWARGS:
				self.criteria[k] = v
			else:
				_logger.warning('Unrecognized key/value - %s : %r' % (k, v))

	@staticmethod
	def message(message, type='info'):
		getattr(_logger, type)(message)
		if GUI_ENABLED:
			nuke.message(message)

	def setContext(self, context):
		if isinstance(context, basestring):
			# Does this need to be done from the root context explicitly?
			context = nuke.toNode(context)
			if context is None:
				raise ValueError('Context must be a valid Nuke node name if passed as a string.')
		elif not isinstance(context, nuke.Node):
			raise TypeError('Context %r is not a nuke.Node instance or string.' % context)
		if context.Class() not in ('Group', 'Root'):
			raise TypeError('Invalid node type for context: %s' % context)
		self.context = context

	def setSelectionUse(self, useSelection):
		self.useSelection = useSelection

	def clearCriteria(self):
		self.criteria = {}

	def _getCriteria(self):
		if GUI_ENABLED:
			critGui = DupReadDestroyGUI()
			if not critGui.showModalDialog():
				return None
			self.useSelection = critGui.useSelection
			return critGui.criteria
		else:
			_logger.error('Cannot create prompt GUI in non-GUI Nuke session.')
			return None

	def getNodes(self):
		if self.useSelection:
			with self.context:
				readNodes = [n for n in nuke.selectedNodes() if n.Class() == 'Read']
		else:
			readNodes = nuke.allNodes('Read', self.context)
		if not readNodes:
			return None

		# Filter by regex if it exists
		regex = self.criteria.get('__regex')
		if regex is not None:
			nameRE = re.compile(regex)
			readNodes = [n for n in readNodes if nameRE.match(n.name())]
		return readNodes

	def destroy(self):
		'''
		Main class instance entry point.
		'''
		if not self.criteria:
			# This will contain ALL the knob names, not just
			# the ones to use, so need to filter by value.
			self.criteria = self._getCriteria()
		if self.criteria is None:
			return
		readNodes = self.getNodes()
		if readNodes is None:
			self.message('No nodes to de-dupe.', 'error')
			return
		filterKnobs = [k for k, v in self.criteria.iteritems() if k != '__regex' and v]
		# All knob criteria were False
		if not filterKnobs:
			return
		self.processNodes(readNodes, filterKnobs)

	@staticmethod
	def processNodes(nodeList, filterKnobs):
		'''
		Worker method that does the actual de-duplication.
		Instantiation can be bypassed by passing a node
		list and list of knob names to filter with.
		'''
		nodeValMap = collections.defaultdict(list)
		for node in nodeList:
			nodeValMap[tuple([node[kName].value() for kName in filterKnobs])].append(node)
		for key, matchList in nodeValMap.iteritems():
			if len(matchList) > 1:
				yPos = dict(zip([n.ypos() for n in matchList], matchList))
				keep = yPos[sorted(yPos.keys())[0]]
				matchList.remove(keep)
				for node in matchList:
					node.setSelected(True)
					ps = nuke.createNode("PostageStamp",
										 "name PStamp_%s label %s \
										  hide_input True postage_stamp True \
										  xpos %d ypos %d tile_color 3281491967" %
										  (node.name(), node.name(), node.xpos(), node.ypos()),
										  False)
					ps.setInput(0, keep)
					ps.setSelected(False)
					nuke.delete(node)


if GUI_ENABLED:
	class DupReadDestroyGUI(nukescripts.PythonPanel):
		'''
		GUI class for getting user criteria.
		'''
		FILTER_KNOBS = (('file', ('file', True, True)),
						('proxy', ('proxy', False, True)),
						('format', ('format', False, True)),
						('first', ('first', False, True)),
						('last', ('last', False, False)),
						('frame', ('frame expression', False, True)),
						('origfirst', ('original first', False, True)),
						('origlast', ('original last', False, False)),
						('on_error', ('missing frames', False, True)),
						('colorspace', ('colorspace', False, True)),
						('premultiplied', ('premultiplied', False, True)),
						('raw', ('raw', False, False)),
						('sequence', ('edl sequence', False, True)),
						('edit_num', ('edit num', False, False)),
						('label', ('label', False, True)))
	
		def __init__(self, title='Duplicate Read Destroyer'):
			super(DupReadDestroyGUI, self).__init__(title)

			self.operateOn = nuke.Enumeration_Knob('operate_on', 'Operate On:', ['All', 'Selection'])
			self.addKnob(self.operateOn)

			self.addKnob(nuke.Text_Knob('', '')) # Divider
	
			self.enableRegex = nuke.Boolean_Knob('use_regex', 'Enable Regex Search', False)
			self.enableRegex.setFlag(nuke.STARTLINE)
			self.addKnob(self.enableRegex)
	
			self.regexString = nuke.String_Knob('regex', 'Name Pattern Regex:', '^.+$')
			self.regexString.setTooltip('''Only nodes matching this regular expression will be operated on.
	
	The default value will match any name.''')
			self.regexString.setFlag(nuke.STARTLINE)
			self.regexString.setEnabled(False)
			self.addKnob(self.regexString)
	
			self.addKnob(nuke.Text_Knob('', '')) # Divider
	
			self.addKnob(nuke.Text_Knob('knob_crit_txt', 'Knob Criteria:'))
			self.selectAll = nuke.PyScript_Knob('select_all', 'Select All')
			self.addKnob(self.selectAll)
			self.selectNone = nuke.PyScript_Knob('select_none', 'Select None')
			self.selectNone.clearFlag(nuke.STARTLINE)
			self.addKnob(self.selectNone)

			self.checkBoxes = []
			for kName, settings in self.FILTER_KNOBS:
				label, checked, newLine = settings
				k = nuke.Boolean_Knob(kName, label, checked)
				if newLine:
					k.setFlag(nuke.STARTLINE)
				else:
					k.clearFlag(nuke.STARTLINE)
				self.addKnob(k)
				self.checkBoxes.append(k)
	
			self.setMinimumSize(330, 420)
	
			self._critDict = {}
			self._useSelection = False
	
		@property
		def criteria(self):
			return self._critDict

		@property
		def useSelection(self):
			return self._useSelection
	
		def addKnob(self, knob):
			knob.setFlag(nuke.NO_ANIMATION | nuke.NO_MULTIVIEW)
			super(DupReadDestroyGUI, self).addKnob(knob)

		def _setAllKnobChecks(self, value):
			for k in self.checkBoxes:
				k.setValue(value)
	
		def knobChanged(self, knob):
			if knob is self.enableRegex:
				self.regexString.setEnabled(self.enableRegex.value())
			elif knob is self.selectAll:
				self._setAllKnobChecks(True)
			elif knob is self.selectNone:
				self._setAllKnobChecks(False)
	
		def _storeCriteria(self, checkVals, regex=True):
			'''
			Stores the user's choices to the panel
			'''
			self._useSelection = self.operateOn.value() == 'Selection'
			if regex:
				self._critDict['__regex'] = self.regexString.value()
			self._critDict.update(zip([k.name() for k in self.checkBoxes], checkVals))
	
		def showModalDialog(self):
			'''
			Show the dialog and store the choices if accepted
			'''
			self.result = super(DupReadDestroyGUI, self).showModalDialog()
			useRegex = self.enableRegex.value()
			checkVals = [k.value() for k in self.checkBoxes]
			if len(set(checkVals)) < 2:
				nuke.message('No knob criteria enabled.')
				self.result = False
			if self.result:
				self._storeCriteria(checkVals, useRegex)
			return self.result
