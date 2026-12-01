.PHONY: help check report run

help:
ifeq ($(strip $(SUBJECT)$(LAB)),)
	@printf '%s\n' 'make help SUBJECT=ibbd LAB=lab1' 'make check SUBJECT=ibbd LAB=lab1' 'make report SUBJECT=ibbd LAB=lab1' 'make run SUBJECT=timp LAB=lab5'
else
	$(if $(and $(SUBJECT),$(LAB)),,$(error Укажите SUBJECT и LAB. См. make help))
	$(MAKE) -C "subjects/$(SUBJECT)/$(LAB)" $@
endif

check report run:
	$(if $(and $(SUBJECT),$(LAB)),,$(error Укажите SUBJECT и LAB. См. make help))
	$(MAKE) -C "subjects/$(SUBJECT)/$(LAB)" $@
