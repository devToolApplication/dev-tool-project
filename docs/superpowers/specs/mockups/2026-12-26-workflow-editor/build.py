import pathlib
d=pathlib.Path('node_modules/bpmn-js/dist')
css=''.join((d/'assets'/p).read_text() for p in ['diagram-js.css','bpmn-js.css','bpmn-font/css/bpmn-embedded.css'])
lib=(d/'bpmn-modeler.production.min.js').read_text().replace('</script','<\\/script')
html=pathlib.Path('template.html').read_text(encoding='utf-8').replace('/*CSS*/',css).replace('/*LIB*/',lib)
pathlib.Path('luong-dich-bpmn.html').write_text(html,encoding='utf-8')
